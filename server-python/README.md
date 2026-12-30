# 拾光市集 · Python 后端

当前主后端使用 FastAPI、SQLAlchemy 2.0 和 MySQL。开发环境默认端口为 8080，启动后可在 http://127.0.0.1:8080/docs 查看接口文档。

## 快速开始

```powershell
cd mall-vue\server-python
Copy-Item .env.example .env      # 填写 MYSQL_PASSWORD 与 JWT_SECRET
uv sync                          # 安装依赖（已锁定版本）
uv run uvicorn app.main:app --port 8080
```

启动时自动：建库（`CREATE DATABASE IF NOT EXISTS`）→ 执行 Alembic 迁移 → 种入演示数据（表非空则跳过）。

- 接口文档：http://127.0.0.1:8080/docs
- 健康检查：http://127.0.0.1:8080/api/health
- 演示账号：`super@shiguang.com / super123`（超级管理员）、`admin@shiguang.com / admin123`（普通管理员）、`13800004210 / 123456`（买家）

前端仍用 `pwsh -File scripts/start-all.ps1` 一键启动（脚本已改为拉起 uvicorn）。

## 配置项

| 变量 | 说明 | 默认 |
| --- | --- | --- |
| `APP_ENV` | 运行环境：`dev` / `prod`（prod 启动强校验） | dev |
| `SERVER_PORT` | 端口 | 8080 |
| `MYSQL_HOST` / `MYSQL_PORT` / `MYSQL_DB` | 数据库 | 127.0.0.1 / 3306 / shiguang_mall |
| `MYSQL_USER` / `MYSQL_PASSWORD` | 账号密码 | 无（必须填写） |
| `JWT_SECRET` | HS256 密钥，Base64 解码后 ≥ 32 字节 | 无（必须填写） |
| `JWT_TTL` | 票据有效期（秒） | 43200 |
| `SEED_ENABLED` | 是否种入演示数据 | true |
| `UPLOAD_DIR` | 图片上传目录（对外 `/files/**`） | upload |
| `LOGIN_MAX_FAILS` / `LOGIN_LOCK_MINUTES` | 登录失败限流 | 5 / 10 |
| `ORDER_PAY_TIMEOUT_MINUTES` | 待付款订单超时自动关闭（≤0 关闭该能力） | 30 |
| `REDIS_URL` | Redis 连接串；留空则降级为进程内缓存与限流 | 空 |
| `CACHE_TTL_SECONDS` | 商城读缓存 TTL | 60 |
| `LOGIN_LIMIT_PER_MINUTE` / `ORDER_LIMIT_PER_MINUTE` | 登录 / 下单每 IP 每分钟上限（≤0 不限制） | 20 / 30 |
| `JOB_INTERVAL_SECONDS` | 定时任务间隔 | 60 |
| `KAFKA_BOOTSTRAP_SERVERS` | Kafka 地址（如 `127.0.0.1:9092`）；留空关闭事件总线，业务走同步逻辑 | 空 |
| `KAFKA_TOPIC_ORDER_EVENTS` | 订单事件 topic | mall.order.events |
| `KAFKA_CONSUMER_GROUP` | 订单事件消费组 | mall-order-worker |
| `KAFKA_TOPIC_DLQ` | 死信 topic | mall.order.events.dlq |
| `KAFKA_MAX_RETRIES` | 消费失败重试次数（退避 1s/3s/9s） | 3 |
| `KAFKA_RETRY_BACKOFF_SECONDS` | 首次重试等待秒数，后续 ×3 | 1 |
| `DEEPSEEK_API_KEY` | DeepSeek 密钥；留空时 AI 接口返回 503，其他功能不受影响 | 空 |
| `DEEPSEEK_BASE_URL` / `DEEPSEEK_MODEL` | OpenAI 兼容地址与模型 | https://api.deepseek.com/v1 / deepseek-chat |
| `AI_MAX_STEPS` / `AI_TIMEOUT_SECONDS` | 单轮工具调用上限 / 模型超时（秒） | 4 / 30 |
| `AI_LIMIT_PER_MINUTE` | 每个账号每分钟问答上限（≤0 不限制） | 20 |
| `AI_ACTION_TTL_SECONDS` | 管理端写操作草案有效期（秒，最小 30） | 300 |
| `LOG_LEVEL` | 日志级别（JSON 结构化输出） | INFO |
| `SENTRY_DSN` | Sentry 上报地址；留空不上报 | 空 |

## 目录结构

```
app/
├─ main.py            应用入口：路由聚合、CORS、/files 静态挂载、启动钩子
├─ core/              config / response / errors / pagination / security / deps / schemas / cache / guard / trace / logging / revocation / eventbus
├─ db/                base / session（同步连接池）/ migrate（建库+迁移）/ models（16 张表）
├─ jobs/              scheduler（定时任务）/ consumer（Kafka 订单事件消费）
├─ modules/           auth account audit category product cart order coupon member setting system ai
├─ seeders/           账号 / 商品 / 订单 / 会员演示数据
└─ support/           金额、商品状态派生、图片魔数嗅探、手机号脱敏
migrations/           Alembic 环境与 0001~0006 迁移
scripts/              export_openapi.py（契约导出/比对）、kafka_dlq.py（死信查看/重放/巡检）、kafka_dlq_check.py（CI 死信链路自检）
docs/                 openapi.json（接口契约快照）
tests/                pytest 接口测试（独立库 shiguang_mall_test）
```

## 约定

- 响应统一 `{code, message, data}`，失败时 `code` 与 HTTP 状态码一致；业务异常抛 `BizError`。
- 请求体统一继承 `CamelModel`，`categoryId` / `orderNo` 等 camelCase 入参可直接反序列化。
- 金额全程 `Decimal`，输出为 JSON 数值；时间输出 ISO 8601。
- JWT 与原 Java 版同构（sub=账号 id，HS256，12h），切换到 Python 后端时已登录用户不掉线；旧库 BCrypt 哈希可直接校验。
- 角色三级：`super_admin` 超级管理员 / `admin` 普通管理员 / `user` 买家。后台业务接口接受前两者；`/api/admin/accounts`、`/api/admin/audit-logs` 仅超管（`require_super_admin`）。
- 改密即失效：`sys_account.pwd_changed_at`（迁移 0006）不早于票据 `iat` 时直接 401，超管重置密码后该账号旧会话立即作废。
- 护栏：不能删除 / 停用 / 降级自己；超管与管理员均至少保留一个可用账号。
- 订单号形如 `#SG202610150012`，前端用 `encodeURIComponent` 拼路径，服务端按普通路径参数接收。

## 开发命令

```powershell
uv run pytest              # 全量接口测试（带覆盖率，门槛 80%）
uv run ruff check .        # 静态检查
uv run ruff format .       # 格式化
uv run mypy                # 类型检查（app/core、app/jobs、app/support）
uv run pre-commit install  # 安装提交钩子（ruff + mypy；push 前跑 pytest）
uv run python scripts/export_openapi.py         # 导出 docs/openapi.json
uv run python scripts/export_openapi.py --check # CI 比对契约
uv run alembic upgrade head
```

## 缓存、限流与定时任务

- 缓存：`app/core/cache.py` 统一后端，配 `REDIS_URL` 走 Redis，否则自动降级进程内 TTL 缓存；`app/core/guard.py` 中间件对 `GET /api/shop/home`、`/api/shop/filters` 做 TTL 缓存，响应头 `X-Cache: HIT/MISS`，任意写请求成功后清空 `shop:` 前缀。商品列表/详情与库存强相关，暂不缓存。
- 限流：同一中间件对登录/注册（`LOGIN_LIMIT_PER_MINUTE`）与下单（`ORDER_LIMIT_PER_MINUTE`）按客户端 IP 固定窗口计数，超限返回 429 `{code:429,...}`；多副本部署时计数经 Redis 共享。
- 定时任务：`app/jobs/scheduler.py` 随进程启动，每 `JOB_INTERVAL_SECONDS` 秒执行超时关单 + 清理 24 小时前的幂等记录，单次异常只记日志。

## 事件总线（Kafka）

- 定位：Kafka 只做**领域事件**，不承担延迟调度；超时关单仍由定时任务扫描，扫描后发事件（Kafka 无原生延迟队列）。
- 事件：`order.created`（下单提交后）、`order.paid`（支付成功）、`order.closed`（取消或超时关单），信封为 `{eventId, type, occurredAt, payload}`，`key` 用订单号保证同单有序。
- 发送：`app/core/eventbus.py`，`acks=all` + 幂等 producer；Broker 不可用或未配置时只记一条告警并返回 `False`，不影响下单/支付。
- 消费：`app/jobs/consumer.py` 后台线程订阅，处理成功再提交位点；用 `sp_idempotency`（`scope="mq"`、`key=eventId`）保证重复投递不重复生效。
- 重试与死信：处理失败按 `1s → 3s → 9s` 退避（`KAFKA_MAX_RETRIES` 次），耗尽后投递到 `KAFKA_TOPIC_DLQ`，事件附加 `_failure`（原因、尝试次数、失败时间）并标记已处理，避免重复副作用；死信也投递失败时记 `CRITICAL` 日志并放弃该条，不阻塞后续消费。
- 当前消费者只记录事件日志。发券、积分和通知尚未接入。
- 在 mall-vue 根目录使用自有开发配置启动 Broker，执行 uv 脚本前切换到 server-python 目录。

```powershell
docker compose --env-file server-python/.env up -d kafka                       # KRaft 单节点，宿主机 9092
# 若 Broker 未开启自动建 topic，先手动创建（主 topic 与死信 topic）：
docker compose --env-file server-python/.env exec kafka /opt/kafka/bin/kafka-topics.sh --bootstrap-server localhost:9092 `
  --create --if-not-exists --topic mall.order.events --partitions 3 --replication-factor 1
docker compose --env-file server-python/.env exec kafka /opt/kafka/bin/kafka-topics.sh --bootstrap-server localhost:9092 `
  --create --if-not-exists --topic mall.order.events.dlq --partitions 1 --replication-factor 1
# server-python/.env 增加 KAFKA_BOOTSTRAP_SERVERS=127.0.0.1:9092 后重启 API
docker compose --env-file server-python/.env exec kafka /opt/kafka/bin/kafka-console-consumer.sh `
  --bootstrap-server localhost:9092 --topic mall.order.events --from-beginning
# 查看死信：
docker compose --env-file server-python/.env exec kafka /opt/kafka/bin/kafka-console-consumer.sh `
  --bootstrap-server localhost:9092 --topic mall.order.events.dlq --from-beginning
# 死信查看 / 重放（默认只预览，加 --send 才真正投递）：
uv run python scripts/kafka_dlq.py
uv run python scripts/kafka_dlq.py --send --event-id <eventId>
# 巡检模式：存在未处理死信时返回非 0（可挂定时任务/发布前检查）：
uv run python scripts/kafka_dlq.py --check
```

- 重放规则：剥离 `_failure`、生成新 `eventId`（否则会被幂等记录拦下），并保留 `replayedFrom` 指向原事件；`key` 仍为订单号。脏数据请先修数/修代码再重放，否则会再次进入死信。
- CI 自检：`scripts/kafka_dlq_check.py` 起 Kafka 服务容器后跑全链路——脏事件进死信、校验 `_failure`、构造可修复死信重放、校验主 topic 出现新 `eventId` 与 `replayedFrom`，失败即阻断流水线。

- 测试不依赖 Broker：`tests/conftest.py` 强制关闭事件总线，发送与幂等消费由 `tests/test_eventbus.py` 用假 producer 覆盖。
- 索引：迁移 `0003` 补 `sp_order(account_id,status,created_at)`、`sp_product(category_id,off_shelf,stock)`、`sys_login_log(account,created_at)`。
- 压测：`uv run python ../scripts/loadtest.py http://127.0.0.1:8080 20 200`（首页/列表/筛选项三条读链路，输出 QPS、P50/P95/MAX、错误率）。

## AI 助手（用户端只读 / 管理端人工确认）

- 端点：
  - `POST /api/app/ai/chat`（买家登录）：只读工具 `search_products` / `list_my_orders` / `get_my_order`，账号由服务端注入，查他人订单按 404。
  - `POST /api/admin/ai/chat`（管理员）：只读 `admin_search_orders` / `admin_search_products` / `admin_lookup_member`；其中订单手机号查询走 `phone` 参数，只精确匹配买家账号手机号，不再模糊匹配收件人手机号；写操作只调用 `propose_*` 生成草案。
  - `POST /api/admin/ai/actions/{token}`，body `{"approve": true|false}`：确认或取消草案。
- 人工闸门：写操作落 `sys_ai_action`（迁移 0005），绑定发起人、默认 300 秒过期、单次有效；确认后才复用现有订单状态机 / 商品服务执行，重复确认 409、过期 410、非发起人 403。
- 安全：AI 输出中的手机号统一脱敏；按账号限流 `AI_LIMIT_PER_MINUTE`；未配置 `DEEPSEEK_API_KEY` 返回 503，不影响其他接口。
- 依赖：`langgraph` + `langchain-core` + `langchain-openai`（OpenAI 兼容协议，`base_url=https://api.deepseek.com/v1`），不引入完整 LangChain。
- 测试：`tests/test_ai.py` 用假模型覆盖只读工具绑定、草案不落库、确认执行一次、过期/越权/取消，以及库存与上下架的真实执行；无需真实 API。
- 真实联调：配置密钥后执行 `uv run python scripts/ai_smoke.py`（自动登录买家/管理员，验证问句、定位、草案生成与确认执行）。

## 可观测性与质量门禁

- 日志：`app/core/logging.py` 输出单行 JSON（时间、级别、logger、message，以及 request_id / account_id / method / path / status / cost_ms / client_ip），`LOG_LEVEL` 可调；`app/core/trace.py` 作为最外层中间件生成或透传 `X-Request-Id` 并在响应头回显。
- 指标：`GET /metrics`（Prometheus 格式，QPS/延迟/5xx；`/metrics` 与 `/files` 自身不计入）。
- 审计：非 GET 的 `/api/admin*` 写操作落 `sys_audit_log`（迁移 0004），含 request_id、account_id、方法、路径、状态码、IP、耗时；写库失败只告警不影响业务。超管可通过 `GET /api/admin/audit-logs`（keyword / method / status / startDate / endDate）检索，前端对应「审计日志」页。
- 异常：配置 `SENTRY_DSN` 即启用 Sentry（错误上报，`send_default_pii=false`），留空完全不加载。
- 票据：JWT 带 `jti`；`POST /api/auth/logout` 吊销当前票据，`POST /api/auth/refresh` 吊销旧票据并换发新票据（吊销名单存缓存，随票据过期自动清理）。无 `jti` 的历史票据继续可用。
- 上传：先按文件头魔数校验真实类型（PNG/JPEG/GIF/WEBP），内容与后缀不一致直接 400 且不落盘。
- 质量：`uv run mypy`（`app/core`、`app/jobs`、`app/support`）+ `pytest` 覆盖率门槛 80%（实测 84%）+ `pre-commit`（ruff、mypy、push 前 pytest）。

## 部署

镜像基于 `python:3.13-slim` + uv 锁定依赖，非 root 运行。演示环境使用一个工作进程，避免首次启动时并行迁移和重复加载模型。就绪探针为 `/api/health/ready`。

```powershell
# 在 mall-vue 根目录执行
pwsh -File scripts/demo.ps1
pwsh -File scripts/demo.ps1 logs
```

演示环境由脚本生成独立的 `.env.demo`，默认访问 http://127.0.0.1:18080。若使用自己的开发配置，在根目录执行 `docker compose --env-file server-python/.env up -d --build --wait`，默认端口为 8080 和 9092。MySQL 镜像初始化 root 账号，其他账号需自行预置权限。保留卷时不要更换初始化密码。Nginx 托管镜像内的前端产物，转发 /api 与 /files，关闭聊天响应缓冲。不要将演示配置用于公网服务。

生产启动必须满足：`APP_ENV=prod`、`JWT_SECRET`（Base64 解码 ≥32 字节）、`MYSQL_PASSWORD` 非空、`SEED_ENABLED=false`，否则进程直接退出（fail-fast）。

探针：`/api/health`（服务信息，前端启动脚本用）、`/api/health/live`（存活）、`/api/health/ready`（数据库不可用时 503）。

CI：`.github/workflows/ci.yml` 两个 job —— 后端 `uv sync --frozen` + ruff + mypy + pytest（覆盖率门槛，自带 MySQL 8.4 与 Kafka 3.9 服务容器）+ 死信链路自检 + OpenAPI 契约比对，前端 `pnpm install --frozen-lockfile` + `pnpm build`。

## 与 Java 版的差异

- 不再使用 MyBatis XML / MyBatis-Plus，改由 SQLAlchemy ORM 与 `select()` 表达，语义等价。
- 建表交由 Alembic 管理，`server-java/src/main/resources/db/schema.sql` 保留作为对照基线。
- 上传目录仍在 `server-python/upload`，对外路径 `/files/yyyyMM/uuid.ext` 不变。
- 新增 Kafka 事件总线（Java 版为同步调用），用于下单/支付/关单后的异步扩展。
- 新增 AI 助手（Java 版无）：买家只读问答，管理员定位 + 写操作草案人工确认，复用既有订单/商品服务。

## 购物指南

登录后调用 POST /api/app/ai/guide，提交 message。未配置模型时可检索原文，配置后支持带引用的生成式问答。详见 [指南配置与评测](../docs/AI.md)。

购物指南支持本地 BGE 混合检索、重排和 POST SSE。请参照 [模型安装与评测](../docs/AI.md) 下载权重。

买家多轮对话使用 Alembic 0007。会话列表与详情位于 /api/app/ai/conversations，偏好读取和更新使用 /api/app/ai/preference。详见 [多轮对话设置](../docs/AI.md)。

购物助手和运营助手使用 LangGraph。聊天响应中的 steps 按执行顺序记录 label、status、ms，管理员审批仍使用独立接口。详见 [工作流说明](../docs/AI.md)。

管理员可在 /admin/knowledge 管理公开知识文档，接口前缀为 /api/admin/knowledge。新增迁移 0008，详见 [知识库管理](../docs/AI.md)。

管理员可在 /admin/ai-monitor 查看 AI 指标并运行检索评测。迁移 0009、可选 Langfuse 和计价设置见 [监控配置](../docs/AI.md)。

图片检索与上架助手使用本地 CLIP。模型安装、校验、接口测试与实测范围见 [图片检索配置](../docs/AI.md)。
