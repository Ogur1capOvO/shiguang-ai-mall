# 拾光市集 · 工程化改造清单

> 适用对象：`mall-vue/`（Vue 3 前端 + `server-python/` FastAPI 后端 + MySQL）。
> 结论先行：保持**单体增强**路线（不拆微服务），按 **P0 交易正确性 → P1 交付底座 → P2 性能与异步 → P3 可观测与质量** 四阶段落地。
> 每一项都给出「现状问题 / 改造内容 / 涉及文件 / 验收标准」，验收以可执行的命令或接口断言为准。

## 落地进度

| 阶段 | 状态 | 交付物 |
| --- | --- | --- |
| P0 交易正确性 | 已完成 | `app/modules/order/{state,inventory}.py`、`app/core/idempotency.py`、`sp_idempotency`（迁移 0002）、`close_expired` 惰性关单、`tests/test_order_safety.py`（6 个用例） |
| P1 交付底座 | 已完成 | `server-python/Dockerfile`、`docker-compose.yml`、`deploy/nginx.conf`、`.github/workflows/ci.yml`、`/api/health/{live,ready}`、`Settings.validate()` fail-fast、pnpm 单锁文件 |
| P2 性能与异步 | 已完成（ARQ/报表导出待有 Redis 环境再接） | `app/core/{cache,guard}.py`、`app/jobs/scheduler.py`、迁移 0003 索引、`scripts/loadtest.py`；基线 163 QPS / P95 105ms / 0% 错误 |
| P3 可观测与质量 | 已完成（RBAC/验证码/前端 TS 迁移/Grafana 面板待环境） | `app/core/{trace,logging,revocation}.py`、`sys_audit_log`（迁移 0004）、`/metrics`、Sentry 可选、`/api/auth/{logout,refresh}`、上传魔数校验、mypy + 覆盖率门槛 80% + pre-commit、`docs/openapi.json` |
| P4 事件驱动（Kafka） | 已完成（本机 Kafka 联调通过：`order.created`/`order.paid` 消费成功、同 `eventId` 重放只生效一次、脏事件退避重试后进 DLQ、死信可重放） | `app/core/eventbus.py`、`app/jobs/consumer.py`、`order.created/paid/closed` 事件、`sp_idempotency` 幂等消费、退避重试 + `mall.order.events.dlq` 死信、`scripts/kafka_dlq.py` 查看/重放 + `scripts/kafka_dlq_check.py` CI 死信链路自检（Kafka 服务容器）、compose `kafka`（KRaft）、`tests/test_eventbus.py`（9 用例）+ `tests/test_dlq_replay.py`（2 用例） |
| P5 AI 助手 | 已完成（买家只读、管理员定位 + 写操作人工确认；假模型测试覆盖，无需真实 API） | `app/modules/ai/`（router / bots / chat / tools_buyer / tools_admin / actions / llm）、`sys_ai_action`（迁移 0005）、`POST /api/{app,admin}/ai/chat`、`POST /api/admin/ai/actions/{token}`、`support/masking.py`、`tests/test_ai.py`（8 用例） |

## 一、现状速查

| 维度 | 已具备 | 缺口 |
| --- | --- | --- |
| 分层与契约 | Controller/Service/Model 分层、统一 `{code,message,data}`、camelCase 入参、Alembic 迁移、pytest 30 用例、ruff | 无 mypy、无覆盖率门槛、无 pre-commit、无 CI |
| 交易正确性 | 下单扣库存、取消/删单回滚、支付状态流转、优惠券核销 | 库存为「读改写 + `max(0,...)` 截断」，并发可超卖；无幂等键；无超时关单；状态流转分散 |
| 运行底座 | uv 锁版本、`.env` 配置、`/api/health` | 无 Docker、无 Nginx、无进程多 worker、无优雅停机、健康检查不分 live/ready |
| 性能 | 列表批量装配（无 N+1）、连接池限流 | 无缓存、首页每次全表聚合、无慢查询治理、无压测基线 |
| 异步 | Kafka 事件总线（下单/支付/关单事件，`sp_idempotency` 幂等消费） | 搜索索引同步、死信重试、事件积压监控 |
| 安全 | bcrypt、JWT(HS256)、登录失败限流（基于 `sys_login_log` 计数）、上传白名单 + 5MB + UUID 重命名、越权按 404 | 无 refresh token/吊销、无 RBAC 表、无审计日志、无验证码/防刷、无 HTTPS |
| 可观测 | uvicorn 默认日志 | 无结构化日志、无 request-id、无指标/追踪/告警 |
| 前端工程 | Vue3 + Router + Pinia + Vite、fetch 封装 | 无 TypeScript、无 ESLint/Prettier、锁文件双份（npm + pnpm） |

## 二、P0 交易正确性（先做，业务风险最高）

### P0-1 库存原子扣减，杜绝超卖

- 改造前先读实体再赋值，`max(0, stock - qty)` 会把不足静默吞成 0。
- [库存模块](../server-python/app/modules/order/inventory.py) 使用条件更新，根据影响行数判定是否扣减成功。
  `UPDATE sp_sku SET stock = stock - :qty WHERE id = :id AND stock >= :qty`；
  商品汇总库存同样方式，任一影响行数为 0 则回滚整单并返回 400「库存不足」。SKU 与商品两层都要命中，避免只扣一层。
- 涉及文件：`app/modules/order/service.py`、`app/db/models/catalog.py`（确认字段非负约束）、`tests/test_cart_order.py`。
- 验收：新增并发用例——同一 SKU 库存 5，10 个线程各买 1 件，断言成功单数 = 5、最终库存 = 0、失败返回 400 而非 500。

### P0-2 下单/支付幂等键

- 现状：前端连点或网络重试会生成两笔订单 / 重复置为已支付。
- 改造：写接口接受 `Idempotency-Key` 头（或订单号 + 状态前置校验），落 `sp_idempotency`（key、account_id、response_json、created_at，唯一索引）；同 key 命中直接回放首次响应。
- 涉及文件：`app/core/deps.py`（新增依赖）、`app/modules/order/router_app.py`、新表迁移 `migrations/versions/0002_*.py`。
- 验收：同 key 并发两次下单，只产生 1 条 `sp_order`，两次响应体一致。

### P0-3 订单状态机收敛

- 现状：`待付款/待发货/已发货/已完成/已取消` 判断散落在 `pay/receive/cancel/ship/delete` 各处字符串比较。
- 改造：抽 `app/modules/order/state.py`，定义允许迁移表 + `assert_transit(order, action)`，所有写操作统一入口。
- 验收：非法迁移用例（已取消再支付、已收货再发货）全部 400，且库存不被重复回滚。

### P0-4 超时关单

- 现状：待付款订单永久占用库存。
- 改造：`created_at` + 超时阈值（配置项 `ORDER_PAY_TIMEOUT_MINUTES`），P2 引入调度后由任务扫描关单；P0 阶段先实现「查询时惰性关单」兜底（读取订单列表/详情时判断超时并回滚库存）。
- 验收：把订单 `created_at` 改为 40 分钟前，再次查询该订单状态变「已取消」且库存已退回。

### P0-5 金额与并发边界复核

- 现状：金额已用 `Decimal`/`Numeric(10,2)`，但 Python 端 `float()` 出现在出参与统计中。
- 改造：统计与判断统一 `Decimal` 运算，仅在出参处转数值；累计类（销量、库存）走 SQL 表达式而非 Python 赋值。
- 验收：`ruff` + 新增用例断言金额四舍五入（`round(amount,2)`）在 2 位小数边界不丢分。

## 三、P1 交付底座

| 项 | 改造内容 | 涉及文件 | 验收 |
| --- | --- | --- | --- |
| Docker 化 | `server-python/Dockerfile`（python:3.13-slim + uv sync --frozen）；根 `docker-compose.yml` 编排 api / mysql / nginx（Redis 随 P2 接入时再加） | 新增 `Dockerfile`、`docker-compose.yml`、`.dockerignore` | `docker compose up -d` 后 `curl /api/health` 返回 code=0，前端可登录 |
| Nginx | 反代 `/api`、`/files`，静态托管 `dist/`，开启 gzip、`client_max_body_size 6m`、接口限流 | `deploy/nginx.conf` | 通过 80 端口访问页面与接口，上传 6MB 以上被拒 |
| CI 流水线 | GitHub Actions：`uv sync --frozen` → `ruff check` → `ruff format --check` → `pytest`；前端 `pnpm i --frozen-lockfile` → `pnpm build` | `.github/workflows/ci.yml` | PR 上两项 job 全绿才允许合并 |
| 生产配置校验 | 启动时校验 `JWT_SECRET` 长度、`MYSQL_PASSWORD` 非空、`SEED_ENABLED=false`，不合规直接 fail-fast | `app/core/config.py` | 故意留空 `JWT_SECRET` 启动应报错退出 |
| 进程与健康 | `uvicorn --workers 4`（或 gunicorn+uvicorn worker）；`/api/health/live`、`/api/health/ready`（ready 探 DB） | `app/modules/system/router.py`、启动脚本 | kill -9 单 worker 服务不中断；DB 断开时 ready 返回 503 |
| 包管理统一 | 删除 `package-lock.json`，统一 pnpm（保留 `pnpm-lock.yaml`） | 前端根目录 | `pnpm install --frozen-lockfile` 成功，`npm` 相关脚本改 `pnpm` |

## 四、P2 性能与异步

| 项 | 改造内容 | 验收 |
| --- | --- | --- |
| Redis 接入 | `app/core/cache.py` 封装 get/set/delete；首页 `home`、筛选项 `filters`、商品详情缓存 60s，写操作后按 key 失效 | 命中缓存时首页 P95 < 50ms；后台改商品后首页立即反映 |
| 限流与防刷 | 登录/注册/下单接口按 IP + 账号滑动窗口限流（Redis），替代纯日志表计数 | 同一 IP 1 分钟 20 次登录返回 429 |
| 异步任务 | 引入 ARQ（轻量，Redis 后端）或 Celery；实现超时关单、券到期清理、报表导出 | 任务失败可重试并落日志；手动触发关单任务使超时订单转已取消 |
| 数据库治理 | 补复合索引：`sp_order(account_id,status,created_at)`、`sp_product(category_id,off_shelf,stock)`、`sp_login_log(account,created_at)`；开启慢查询日志（>200ms） | `EXPLAIN` 后台订单列表无全表扫描；慢查询日志为空 |
| 压测基线 | k6 / locust 脚本覆盖登录、列表、下单三条链路 | 输出 QPS、P95、错误率基线并写入文档 |

## 五、P3 可观测性与质量

### 已落地

| 项 | 实现 | 验收证据 |
| --- | --- | --- |
| 结构化日志 | `app/core/logging.py` 输出单行 JSON（time/level/logger/message/request_id/account_id/method/path/status/cost_ms/client_ip）；`LOG_LEVEL` 可配 | `tests/test_observability.py::test_json_formatter_contains_request_id` |
| request-id | `app/core/trace.py` 最外层中间件：合法外部 `X-Request-Id` 原样透传，否则生成 32 位；响应头回显 | `test_request_id_echoed_and_generated` |
| 指标 | `prometheus-fastapi-instrumentator` 暴露 `GET /metrics`（QPS、延迟、5xx），`/metrics` 与 `/files` 自身不统计 | `test_metrics_endpoint` |
| 异常聚合 | `SENTRY_DSN` 非空时初始化 Sentry（错误上报、`send_default_pii=false`），留空不启用 | 启动日志 `Sentry 异常上报已启用` |
| 审计日志 | 表 `sys_audit_log`（迁移 0004）；中间件记录非 GET 的 `/api/admin*` 写操作（request_id/account_id/method/path/status/ip/cost_ms），写入失败只告警 | `test_admin_write_writes_audit_log` |
| 票据吊销 | JWT 增加 `jti`；`POST /api/auth/logout`、`POST /api/auth/refresh`（旧票据立即失效、换发新票据），吊销名单存 cache 并按剩余有效期过期；无 `jti` 老票据保持兼容 | `test_logout_revokes_token`、`test_refresh_rotates_token` |
| 上传内容嗅探 | `app/support/image_magic.py` 手写 PNG/JPEG/GIF/WEBP 魔数校验，内容与后缀不一致 400，不落盘 | `test_upload_rejects_fake_image`、`test_upload_accepts_real_png` |
| 类型与覆盖率 | `mypy` 覆盖 `app/core`、`app/jobs`、`app/support`；`pytest` 默认带覆盖率，门槛 80%（实测 85%） | `uv run mypy`、`uv run pytest` |
| 提交钩子 | `.pre-commit-config.yaml`：ruff check/format + mypy（commit），pytest（push） | `uv run pre-commit run --all-files` |
| 契约导出 | `scripts/export_openapi.py` 生成 `docs/openapi.json`，`--check` 供 CI 比对 | CI `校验 OpenAPI 契约` 步骤 |

### 暂不做（明确边界）

- **Grafana 看板与告警规则**：需要实际 Prometheus/Grafana 环境，本仓库先保证 `/metrics` 可被采集；规则文件在接入环境时补。
- **RBAC 权限表**：现有 `role == "admin"` 已满足双角色模型，建权限表收益低，留待多角色需求出现。
- **登录验证码**：需前端配合改造（清单要求前端不动），先用固定窗口限流兜底。
- **前端 TypeScript 迁移 / ESLint**：属于前端重构，与本轮后端工程化分开推进。
- **前端 `window.onerror` 上报**：同上，不修改前端代码。

### 后续可选项

- **异常聚合**：沿用 Sentry，前端接入时同步开启。
- **契约测试**：`docs/openapi.json` 已入库，可据此生成前端 client 或做破坏性变更检测。

## 六、P4 事件驱动（Kafka）

> 订单事件在交易完成后异步处理。Kafka 无原生延迟队列，因此“超时关单”仍由调度扫描，扫描后发事件。

| 项 | 实现 | 验收 |
| --- | --- | --- |
| 事件总线 | `app/core/eventbus.py`：未配置 `KAFKA_BOOTSTRAP_SERVERS` 即关闭；`acks=all` + 幂等 producer；发送失败只告警 | `test_publish_disabled_returns_false`、`test_publish_swallows_broker_error` |
| 事件契约 | 信封 `{eventId, type, occurredAt, payload}`，`key` 用订单号保证同单有序 | `test_publish_builds_envelope` |
| 发送点 | 下单提交后 `order.created`、支付成功 `order.paid`、取消/超时 `order.closed` | `test_order_and_pay_publish_events`（测试中用假 producer 断言） |
| 消费与幂等 | `app/jobs/consumer.py` 后台线程、手动提交位点；`sp_idempotency(scope="mq", key=eventId)` 去重 | `test_consumer_handle_is_idempotent` |
| 重试与死信 | 失败退避 `1s/3s/9s`（`KAFKA_MAX_RETRIES`），耗尽投 `mall.order.events.dlq` 并附 `_failure`；死信投递也失败记 `CRITICAL` 后放弃该条 | `test_consumer_retries_then_succeeds`、`test_consumer_dead_letters_after_retries`、`test_dead_letter_failure_is_isolated`、`test_missing_order_no_goes_dead_letter` |
| 死信重放 | `scripts/kafka_dlq.py`：默认预览，`--send` 才投递；支持按 `eventId`/`orderNo` 过滤；重放换新 `eventId` 并保留 `replayedFrom` | `test_dlq_replay.py`（过滤 + 事件重写），真实 Broker 重放后主 topic 出现 `replayedFrom` 且被消费者正常处理 |
| 每次提交死信检查 | CI 起 `apache/kafka:3.9.0` 服务容器，执行 `scripts/kafka_dlq_check.py`：脏事件→死信→校验 `_failure`→重放→主 topic 校验；另提供 `kafka_dlq.py --check` 供真实环境巡检（有死信返回非 0） | CI 步骤「死信链路自检」本地以 `KAFKA_MAX_RETRIES=0` 跑通；`--check` 实测有死信时 exit=1 |
| 降级 | 未配置或 Broker 不可用：业务照常，事件只丢不重 | 全量测试在无 Broker 环境 60 passed |
| 本地 Broker | `docker-compose.yml` 新增 `apache/kafka:3.9.0`（KRaft 单节点，宿主机 9092 / 容器 29092） | `docker compose up -d kafka` + `kafka-console-consumer` 看到事件 |

**联调记录（2026-12-23，本机 `apache/kafka:4.4.0`）**：下单/支付真实产生两条事件（`key=#SG20261223142655426`），API 消费者日志依次出现「新订单已接收」「订单已支付」；重放同一 `eventId` 后日志为「重复事件已跳过」，`sp_idempotency` 仅 1 条记录。死信链路：投递缺 `orderNo` 的脏事件后，日志按 `1.0s/3.0s/9.0s` 三次退避重试，最终 DLQ 收到 `{"_failure":{"reason":"order.created 缺少 orderNo","attempts":4,...}}`。重放链路：`scripts/kafka_dlq.py` 预览到死信后用 `--send` 重放，新事件带 `replayedFrom` 且 `eventId` 已更换（`dlq-valid-20261223-001 → 6d956bca…`），消费者日志出现「新订单已接收」，未被幂等拦截。注意：该 Broker 关闭了自动建 topic，需先手动创建 `mall.order.events` 与 `mall.order.events.dlq`。

**暂不做**：ES 索引同步（需商品写路径全量埋点）、消费积压指标（需 Kafka Exporter）、死信批量重放的定时任务化。

## 七、P5 AI 助手（角色隔离 + 人工确认）

> 定位：用户端只读问答，管理端可定位可起草；数据库写操作必须由管理员二次确认，AI 不直接落库。

| 项 | 实现 | 验收 |
| --- | --- | --- |
| 角色隔离 | `POST /api/app/ai/chat` 只绑定 `search_products` / `list_my_orders` / `get_my_order`，账号由服务端注入；`POST /api/admin/ai/chat` 才有后台工具与 `propose_*` | `test_buyer_chat_only_binds_readonly_tools`、`test_buyer_tools_reject_other_orders` |
| 人工确认闸门 | 写操作落 `sys_ai_action`（迁移 0005）：token、发起人、TTL（默认 300s）、单次有效；确认后才复用订单状态机 / 商品服务执行 | `test_admin_draft_needs_confirmation`、`test_admin_action_expired`、`test_admin_action_ownership_and_cancel` |
| 可执行写操作 | 发货、取消订单（回滚库存）、商品上下架、按 SKU 改库存并回算总库存 | `test_admin_stock_and_shelf_actions` |
| 安全与降级 | 手机号脱敏输出、按账号限流、未配 `DEEPSEEK_API_KEY` 返回 503；模型/工具异常回填给模型或统一 503，不污染业务 | `test_chat_requires_key`、`test_admin_read_tools_mask_phone` |
| 依赖选型 | 仅 `langchain-core` + `langchain-openai`（DeepSeek OpenAI 兼容），不引入完整 LangChain / LangChain4j | `uv run pytest`：70 passed，覆盖率 83.76% |

**暂不做**：流式输出、多轮对话持久化、向量检索、前端聊天组件（本轮不动前端）。

## 八、组件选型对照

| 能力 | 首选 | 备选 | 取舍理由 |
| --- | --- | --- | --- |
| 缓存/限流 | Redis 7 | Memcached | 需要锁与滑动窗口，Redis 数据类型更全 |
| 异步任务 | ARQ | Celery + RabbitMQ | 已有 Redis，ARQ 与 asyncio 契合；任务量大再上 Celery |
| 反向代理 | Nginx | Caddy | 成熟、限流与静态托管现成，团队普遍熟悉 |
| 指标 | Prometheus + Grafana | OpenTelemetry Collector | 单体场景够用，后续接 OTel 不冲突 |
| 异常 | Sentry | 自建 ELK 告警 | 开箱即用，前后端一套 |
| 容器编排 | docker-compose | K8s | 单机足够，K8s 属过度设计 |
| 接口层 | 保留 fetch 封装 | axios | 现有封装已统一解包，无必要替换 |

## 九、明确不做（边界）

- 不拆微服务、不引入服务网格与分布式事务（当前体量收益为负）。
- 不重写前端框架，不做 SSR。
- 不引入 Elasticsearch 做商品搜索，先用 MySQL 全文/前缀索引即可。
- 不改造 `server-java/`，保持对照基线。

## 十、总验收门禁

1. `uv run ruff check .`、`uv run ruff format --check .`、`uv run mypy app/core app/jobs app/support` 全绿。
2. `uv run pytest` 通过（已内置 `--cov=app --cov-fail-under=80`，实测 85%）。
3. `docker compose up -d` 后新环境从零可登录、可下单、可支付。
4. 并发扣减用例无超卖；重复提交无重复订单；超时订单自动取消。
5. `/metrics` 有数据，日志可按 request-id 串联，`/api/health/ready` 正确反映 DB 状态。
