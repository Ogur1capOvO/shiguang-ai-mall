# 拾光市集 · 开发手册

> 适用仓库：`mall-vue/`（Vue 3 前端 + `server-python/` FastAPI 后端 + MySQL）
> 读者对象：接手本项目的后端、前端、测试与运维同学
> 文档目标：读完能独立启动项目、理解核心链路、按规范新增功能，并知道去哪里排查问题
> 维护约定：代码即事实。修改接口、配置项、数据表或部署方式时，同步更新本文对应章节

---

## 目录

1. [项目概览](#1-项目概览)
2. [快速开始](#2-快速开始)
3. [技术栈与选型](#3-技术栈与选型)
4. [目录结构](#4-目录结构)
5. [架构设计](#5-架构设计)
6. [数据模型](#6-数据模型)
7. [API 手册](#7-api-手册)
8. [前端开发指南](#8-前端开发指南)
9. [后端开发指南](#9-后端开发指南)
10. [测试与质量门禁](#10-测试与质量门禁)
11. [部署与运维](#11-部署与运维)
12. [安全设计](#12-安全设计)
13. [常见问题与踩坑](#13-常见问题与踩坑)
14. [附录](#14-附录)

---

## 1. 项目概览

### 1.1 业务定位

**拾光市集** 是一套 PC 端商城系统（买家端 + 运营后台），按设计稿 `../index.html` 与 `../pages/*.html` 复刻：

- **用户端商城**（`/`）：首页、商品列表/详情、购物车、下单支付、订单管理、个人中心、AI 购物助手
- **后台运营端**（`/admin`）：数据概览、商品、分类、订单、会员、营销、店铺设置、AI 运营助手；超级管理员（`super_admin`）额外拥有账号管理与审计日志

两端共用一套 Vue 前端代码、同一套 FastAPI 后端与同一个 MySQL 库，通过 JWT 中的 `role` 区分权限。

### 1.2 系统组成

| 组成 | 位置 | 说明 |
| --- | --- | --- |
| 前端 | `src/` | Vue 3 + Vite，开发端口 5273，`/api`、`/files` 代理到 8080 |
| 主后端 | `server-python/` | FastAPI + SQLAlchemy 2.0，端口 8080，当前生产使用版本 |
| 对照后端 | `server-java/` | Spring Boot 3.2 + MyBatis-Plus，保留作接口契约基线，不参与新功能 |
| 数据库 | MySQL 8 | 库名默认 `shiguang_mall`，共 16 张表 |
| 中间件 | Redis / Kafka | 均可选；未配置时自动降级或关闭，不影响主流程 |

### 1.3 关键业务链路

**下单支付主链路**

```
前端购物车勾选
  → POST /api/app/orders（支持 Idempotency-Key）
  → 校验商品/库存/优惠券
  → 原子扣减 SKU 与商品汇总库存
  → 写 sp_order + sp_order_item（商品快照）
  → 发布 order.created（Kafka 可选）
  → 返回订单号
  → POST /api/app/orders/{orderNo}/pay → 状态转「待发货」→ 发布 order.paid
```

**取消与超时关单**

- 用户主动取消：`WAIT_PAY` / `WAIT_SHIP` → `CANCELED`，回滚库存与销量
- 定时任务每 `JOB_INTERVAL_SECONDS` 秒扫描超时未支付订单，关闭并回滚库存，发布 `order.closed`
- 读取订单时还有惰性关单兜底，避免定时任务未跑到时展示过期状态

**AI 写操作人工闸门**

```
管理员提问
  → /api/admin/ai/chat
  → 模型调用只读工具定位数据
  → 写操作调用 propose_*，只写 sys_ai_action（草案，不碰业务表）
  → 前端展示草案卡（token + 摘要 + 过期时间）
  → 管理员 POST /api/admin/ai/actions/{token} {"approve": true}
  → 复用订单状态机 / 商品服务真正执行
```

**Kafka 事件流**

```
业务代码 publish()
  → mall.order.events（key=订单号，保证同单有序）
  → 后台消费线程
  → sp_idempotency（scope=mq, key=eventId）去重
  → 处理失败按 1s/3s/9s 退避重试
  → 仍失败投递 mall.order.events.dlq，附 _failure 元数据
  → scripts/kafka_dlq.py 可预览/重放（重放生成新 eventId）
```

### 1.4 明确边界

- 不拆微服务，单体增强路线
- 不重写前端框架，不做 SSR
- 不引入 Elasticsearch，商品搜索先用 MySQL
- 不改造 `server-java/`，仅作为接口与实现对照
- Kafka 只做领域事件，不承担延迟调度；超时关单仍由定时任务负责

---

## 2. 快速开始

### 2.1 环境要求（Windows）

| 依赖 | 版本要求 | 说明 |
| --- | --- | --- |
| Python | 3.12+（推荐 3.13） | 后端运行时 |
| uv | 最新版 | Python 包与虚拟环境管理 |
| Node.js | 20+ | 前端构建 |
| pnpm | 10 | 前端包管理，禁止与 npm 混用 |
| MySQL | 8.x | 本地默认 `127.0.0.1:3306` |
| Docker | 可选 | 一键起 MySQL / Redis / Kafka / Nginx |

### 2.2 首次启动

```powershell
# 1. 进入前端根目录并安装依赖
cd d:\javaproject\js\js\work\mall-design\mall-vue
pnpm install

# 2. 准备后端配置
cd server-python
Copy-Item .env.example .env
# 编辑 .env：至少填写 MYSQL_PASSWORD 与 JWT_SECRET

# 3. 安装后端依赖（锁定版本）
uv sync

# 4. 启动后端（自动建库、迁移、种演示数据）
uv run uvicorn app.main:app --port 8080

# 5. 另开终端启动前端
cd ..
pnpm dev
```

访问地址：

- 用户端：<http://localhost:5273/>
- 后台：<http://localhost:5273/admin/login>
- 接口文档：<http://127.0.0.1:8080/docs>
- 健康检查：<http://127.0.0.1:8080/api/health>

### 2.3 演示账号

首次启动且 `SEED_ENABLED=true` 时自动写入，表非空则跳过：

| 端 | 账号 | 密码 | 角色 |
| --- | --- | --- | --- |
| 后台 | `super@shiguang.com` | `super123` | 超级管理员（账号管理 / 审计日志） |
| 后台 | `admin@shiguang.com` | `admin123` | 普通管理员（业务模块） |
| 用户端 | `13800004210` | `123456` | 买家 |

其余演示买家账号密码同为 `123456`，可在后台「账号管理」（仅超管可见）查看列表（接口不回传密码）。

老库升级后若不存在超级管理员，启动时会把 `id` 最小的管理员自动提升为 `super_admin` 并打 WARNING 日志；需要独立超管时用 `super@shiguang.com` 登录后手工新建。

### 2.4 一键脚本（Windows）

```powershell
pwsh -File scripts/start-all.ps1           # 启动后端 + 前端（已在运行则跳过）
pwsh -File scripts/start-all.ps1 -Status   # 查看端口 / PID / 健康状态
pwsh -File scripts/start-all.ps1 -Stop     # 停止两个服务
```

日志位置：`.shots\backend.out.log`、`.shots\vite.out.log`。

### 2.5 环境变量最小集

```dotenv
APP_ENV=dev
MYSQL_HOST=127.0.0.1
MYSQL_PORT=3306
MYSQL_DB=shiguang_mall
MYSQL_USER=root
MYSQL_PASSWORD=你的数据库密码

# Base64 编码且解码后 >= 32 字节
JWT_SECRET=你的密钥
```

完整配置见 [附录 A](#附录-a配置项全表) 或 `server-python/README.md`。

---

## 3. 技术栈与选型

### 3.1 前端

| 能力 | 选型 | 说明 |
| --- | --- | --- |
| 框架 | Vue 3.5 | Composition API，单文件组件 |
| 路由 | Vue Router 4 | history 模式，路由懒加载，登录守卫 |
| 状态 | Pinia 2 | 后台登录态、买家登录态、购物车、UI、外观主题 |
| 构建 | Vite 6 | 开发端口 5273，`/api`、`/files` 代理 |
| 请求 | 原生 `fetch` 封装 | `src/api/http.js` 统一解包与错误处理，未使用 axios |
| 样式 | 原生 CSS + 设计变量 | `src/styles/theme.css` 定义色彩与圆角；`ui.css` / `admin.css` / `web.css` 分层 |
| 语言 | JavaScript | 当前未迁移 TypeScript |
| 包管理 | pnpm | 仅保留 `pnpm-lock.yaml` |

### 3.2 后端

| 能力 | 选型 | 说明 |
| --- | --- | --- |
| Web 框架 | FastAPI 0.115 | 自动生成 OpenAPI，依赖注入 |
| ASGI | Uvicorn 0.34 | 生产镜像 2 worker |
| 配置 | pydantic-settings | `.env` + 环境变量，启动强校验 |
| ORM | SQLAlchemy 2.0 | `Mapped` / `mapped_column` 风格 |
| 驱动 | PyMySQL | `mysql+pymysql` |
| 迁移 | Alembic 1.14 | 启动时自动 `upgrade head` |
| 校验 | Pydantic 2.10 | `CamelModel` 兼容 camelCase |
| 鉴权 | PyJWT + bcrypt | HS256，12 小时，jti 支持吊销 |
| 缓存/限流 | Redis 5（可选） | 未配置时降级进程内实现 |
| 事件 | confluent-kafka | 幂等 producer、acks=all |
| AI | LangGraph + langchain-core + langchain-openai | DeepSeek OpenAI 兼容接口 |
| 可观测 | Prometheus + Sentry + JSON 日志 | `/metrics`、request-id 全链路 |
| 包管理 | uv | `pyproject.toml` + `uv.lock` 锁定 |

### 3.3 基础设施与工程化

| 能力 | 选型 |
| --- | --- |
| 数据库 | MySQL 8.4（utf8mb4） |
| 缓存 | Redis 7（可选） |
| 消息队列 | Apache Kafka 3.9（KRaft 单节点，可选） |
| 反向代理/静态托管 | Nginx 1.27 |
| 容器编排 | docker-compose |
| CI | GitHub Actions（后端 ruff + mypy + pytest + DLQ 自检 + OpenAPI 比对；前端构建） |
| 提交钩子 | pre-commit（ruff、mypy、push 前 pytest） |

### 3.4 选型理由

| 决策 | 理由 |
| --- | --- |
| FastAPI 替代 Spring Boot | 开发迭代快、依赖少、OpenAPI 原生；保持接口契约不变，前端零改动 |
| 保留 Java 版 | 作为契约与行为基线，便于对照排查 |
| 原生 fetch 而非 axios | 现有封装已统一解包 `{code,message,data}`，替换收益低 |
| Redis 可选 + 进程内降级 | 本地开发与测试无需外部依赖；生产配置后多副本共享 |
| Kafka 可选 + 静默降级 | 中间件不可用不能拖垮交易主链路 |
| 单体而非微服务 | 当前体量下分布式事务与运维成本大于收益 |
| AI 写操作草案制 | AI 不直接落库，降低误操作与越权风险 |

---

## 4. 目录结构

### 4.1 仓库根目录

```
mall-design/
├─ index.html / pages/      原始设计稿（只读参考）
├─ styles.css               设计稿样式
├─ images/                  设计稿图片
└─ mall-vue/                实际应用
```

### 4.2 前端 `mall-vue/`

```
mall-vue/
├─ src/
│  ├─ api/                  接口层（每个业务域一个文件）
│  │  ├─ http.js            统一请求、解包、ApiError
│  │  ├─ authApi.js         adminLogin / userLogin / register
│  │  ├─ shopApi.js         首页 / 筛选 / 商品列表 / 详情
│  │  ├─ cartApi.js         购物车
│  │  ├─ orderApi.js        买家订单
│  │  ├─ couponApi.js       优惠券
│  │  ├─ memberApi.js       会员
│  │  ├─ accountsApi.js     后台账号
│  │  ├─ adminCatalogApi.js 后台商品 / 分类
│  │  ├─ dashboardApi.js    仪表盘 / 演示数据
│  │  ├─ settingsApi.js     店铺设置
│  │  └─ aiApi.js           AI 问答与草案确认
│  ├─ components/
│  │  ├─ base/              DCheck / DPagination / DStepper / Icon / Toast
│  │  ├─ web/               ProductCard / WebAppearance / WebLoginModal / WebAiAssistant
│  │  ├─ admin/             DonutChart / LineChart
│  │  └─ ai/                AiChatPanel
│  ├─ layouts/              AdminLayout / WebLayout
│  ├─ router/index.js       路由表 + 登录守卫
│  ├─ stores/               auth / webAuth / cart / ui / appearance
│  ├─ styles/               theme / index / ui / admin / web / appearance
│  ├─ utils/format.js       金额、日期等格式化
│  ├─ views/
│  │  ├─ web/               Home / ProductList / ProductDetail / Cart /
│  │  │                     Orders / OrderDetail / Mine
│  │  └─ admin/             Login / Dashboard / ProductList / ProductForm /
│  │                        OrderList / Users / Accounts / Categories /
│  │                        Marketing / AiAssistant / Settings
│  └─ main.js
├─ scripts/                 start-all.ps1 + smoke-*.mjs + loadtest.py
├─ deploy/nginx.conf        Nginx 配置
├─ docs/                    工程清单 + 本开发手册
├─ server-python/           主后端
├─ server-java/             对照后端
├─ docker-compose.yml
├─ vite.config.js
└─ package.json
```

### 4.3 后端 `server-python/`

```
server-python/
├─ app/
│  ├─ main.py               应用入口：路由聚合、中间件、启动钩子
│  ├─ core/
│  │  ├─ config.py          配置与启动强校验
│  │  ├─ response.py        统一响应 {code,message,data}
│  │  ├─ errors.py          BizError + 全局异常处理
│  │  ├─ pagination.py      分页结构
│  │  ├─ security.py        JWT / bcrypt
│  │  ├─ deps.py            登录态依赖、管理员校验、客户端 IP
│  │  ├─ schemas.py         CamelModel 入参基类
│  │  ├─ cache.py           缓存与限流（Redis / 内存降级）
│  │  ├─ guard.py           读缓存、写限流、写后失效中间件
│  │  ├─ trace.py           request-id 中间件
│  │  ├─ logging.py         单行 JSON 日志
│  │  ├─ revocation.py      JWT 吊销名单
│  │  ├─ idempotency.py     写接口幂等
│  │  └─ eventbus.py        Kafka 生产者与事件信封
│  ├─ db/
│  │  ├─ base.py            Declarative Base
│  │  ├─ session.py         同步引擎与会话
│  │  ├─ migrate.py         建库 + Alembic upgrade
│  │  └─ models/            16 张表模型
│  ├─ jobs/
│  │  ├─ scheduler.py       超时关单 + 幂等记录清理
│  │  └─ consumer.py        Kafka 消费、重试、死信
│  ├─ modules/
│  │  ├─ auth/              登录、注册、登出、续期
│  │  ├─ account/           后台账号管理
│  │  ├─ category/          分类管理
│  │  ├─ product/           商城商品 + 后台商品
│  │  ├─ cart/              购物车
│  │  ├─ order/             订单、库存、状态机
│  │  ├─ coupon/            优惠券
│  │  ├─ member/            会员
│  │  ├─ setting/           店铺设置
│  │  ├─ system/            健康检查、仪表盘、上传、演示数据
│  │  └─ ai/                AI 问答、工具、草案
│  ├─ seeders/              演示数据（幂等）
│  └─ support/              金额、状态派生、图片魔数、手机号脱敏
├─ migrations/versions/     0001~0005
├─ scripts/                 openapi 导出、DLQ、AI 联调
├─ tests/                   12 个测试文件 + conftest
├─ Dockerfile
├─ alembic.ini
└─ pyproject.toml
```

---

## 5. 架构设计

### 5.1 请求链路

```
浏览器
  → Vite dev proxy / Nginx（/api、/files）
  → TraceMiddleware        生成/透传 X-Request-Id
  → ShopGuardMiddleware    GET 读缓存、POST 限流、写后清缓存
  → CORSMiddleware
  → Router                 路径参数 + Pydantic 校验
  → require_login / require_admin（回表校验账号状态）
  → Service                业务规则、事务
  → SQLAlchemy / MySQL
  → response.ok / BizError → 统一 JSON
```

中间件顺序在 `app/main.py` 中“后添加者最外层”：`TraceMiddleware` 覆盖全链路，包括缓存命中与限流响应。

### 5.2 统一响应与异常

成功：

```json
{ "code": 0, "message": "ok", "data": {} }
```

失败：

```json
{ "code": 400, "message": "库存不足", "data": null }
```

约定：

- `code` 与 HTTP 状态码一致，`0` 表示成功
- 业务异常统一抛 `BizError(message, code)`，由全局处理器转 JSON
- 参数校验失败返回 400，并把字段名拼进 message
- 未捕获异常返回 500「服务器内部错误」，同时记录堆栈
- 404 返回「接口不存在：路径」

分页：

```json
{ "list": [], "total": 0, "page": 1, "size": 8, "pages": 1, "summary": {} }
```

`summary` 可选；页码最小 1，每页上限 50（`core/pagination.py`）。

### 5.3 鉴权与会话

- 算法：HS256，`sub` 为账号 id，附带 `account`、`role`、`jti`、`iat`、`exp`
- 有效期：`JWT_TTL`，默认 43200 秒（12 小时）
- 密钥：`JWT_SECRET`，Base64 解码后至少 32 字节；不足直接启动失败
- 校验：每个请求回表查 `sys_account`，账号不存在或状态非「正常」立即 401
- 登录入口拆分：
  - `POST /api/auth/admin/login` 只接受管理员（`super_admin` / `admin`）
  - `POST /api/auth/user/login` 只接受买家
  - `POST /api/auth/login` 兼容旧版 `loginAs` 参数
- 角色三级：`super_admin` 超级管理员 / `admin` 普通管理员 / `user` 买家；后台业务接口接受前两者，账号管理与审计日志仅 `super_admin`
- 改密即失效：`sys_account.pwd_changed_at` 不早于票据 `iat` 时该票据直接 401，重置密码后该账号所有旧会话立即作废
- 失败锁定：同一账号 10 分钟内失败 5 次，锁定 10 分钟
- 登出/续期：`jti` 写入吊销名单（缓存，按剩余有效期清理）；无 `jti` 的历史票据保持兼容

前端两套独立存储：

| 端 | Storage Key | 持久化 |
| --- | --- | --- |
| 后台 | `sg_admin_token` / `sg_admin_user` | 记住登录用 localStorage，否则 sessionStorage |
| 用户端 | `sg_web_token` / `sg_web_user` | localStorage |

### 5.4 缓存、限流与定时任务

**缓存**（`core/cache.py` + `core/guard.py`）

- 配置 `REDIS_URL` 走 Redis，否则进程内 TTL 缓存
- 仅缓存 `GET /api/shop/home`、`GET /api/shop/filters`
- 响应头 `X-Cache: HIT/MISS`
- 任意写请求成功后清空 `shop:` 前缀
- 商品列表/详情与库存强相关，暂不缓存

**限流**

- 登录/注册：每 IP 每分钟 `LOGIN_LIMIT_PER_MINUTE`，默认 20
- 下单：每 IP 每分钟 `ORDER_LIMIT_PER_MINUTE`，默认 30
- AI：每账号每分钟 `AI_LIMIT_PER_MINUTE`，默认 20
- 超限返回 429 `{code:429,...}`
- 多副本部署时计数经 Redis 共享

**定时任务**（`jobs/scheduler.py`）

- 随进程启动，间隔 `JOB_INTERVAL_SECONDS`（最小 10 秒）
- 任务：关闭超时未支付订单 + 清理 24 小时前幂等记录
- 单次异常只记日志，不退出循环

### 5.5 幂等与库存

**写接口幂等**（`core/idempotency.py`）

- 前端可传 `Idempotency-Key` 请求头
- 先抢占 `(scope, key)` 唯一记录，再执行业务
- 成功才落 `payload`；失败整单回滚，允许同 key 重试
- 并发重复请求命中「处理中」返回 409
- 当前用于下单等写操作

**库存原子扣减**（`modules/order/inventory.py`）

```sql
UPDATE sp_sku
SET stock = stock - :qty
WHERE id = :sku_id AND stock >= :qty;
```

- 判定与扣减在同一条 UPDATE 完成，`rowcount = 0` 即库存不足
- SKU 与商品汇总库存两层都要命中，任一失败整单回滚
- 退回库存时销量用 `GREATEST(sales - qty, 0)` 兜底

### 5.6 订单状态机

`modules/order/state.py` 集中定义：

| 动作 | 源状态 | 目标状态 | 触发方 |
| --- | --- | --- | --- |
| `pay` | 待付款 | 待发货 | 买家 |
| `ship` | 待发货 | 已发货 | 管理员 / AI 草案 |
| `receive` | 已发货 | 已完成 | 买家 |
| `cancel` | 待付款、待发货 | 已取消 | 买家 / 管理员 / AI 草案 |
| `close` | 待付款 | 已取消 | 定时任务 / 惰性关单 |

规则：

- 所有写操作先 `transit(order, action)` 校验，非法流转 400
- 状态更新使用条件 UPDATE 锁定源状态，防止并发重复流转
- 取消/关单必须回滚库存，且只回滚一次

### 5.7 事件总线

| 项 | 说明 |
| --- | --- |
| 开关 | `KAFKA_BOOTSTRAP_SERVERS` 为空即整体关闭 |
| 信封 | `{eventId, type, occurredAt, payload}` |
| 事件 | `order.created`、`order.paid`、`order.closed` |
| Key | 订单号，保证同一订单进同一分区、消费有序 |
| 生产者 | `acks=all` + 幂等 producer；失败只告警 |
| 消费者 | 后台线程，手动提交位点 |
| 幂等 | `sp_idempotency`，`scope="mq"`，`key=eventId` |
| 重试 | `1s → 3s → 9s`，次数 `KAFKA_MAX_RETRIES` |
| 死信 | `KAFKA_TOPIC_DLQ`，附 `_failure`（原因、尝试次数、时间） |
| 死信失败 | 记 CRITICAL 并放弃该条，不阻塞后续消费 |
| 重放 | 剥离 `_failure`、生成新 `eventId`、保留 `replayedFrom` |

当前处理器为占位实现（记录日志），真实业务可在此扩展发券、加积分、推送通知。

### 5.8 AI 助手

**角色隔离**

| 端 | 端点 | 工具 |
| --- | --- | --- |
| 买家 | `POST /api/app/ai/chat` | `search_products`、`list_my_orders`、`get_my_order`（只读，账号服务端注入） |
| 管理员 | `POST /api/admin/ai/chat` | `admin_search_orders`、`admin_search_products`、`admin_lookup_member`、`propose_*` |
| 管理员 | `POST /api/admin/ai/actions/{token}` | 确认/取消草案 |

**写操作草案**

- 落 `sys_ai_action`，只记录 token、发起人、工具、参数、摘要、过期时间
- 默认 300 秒过期，单次有效，仅发起人可确认
- 确认后才复用订单状态机 / 商品服务执行
- 状态：`pending`、`confirmed`、`cancelled`、`expired`、`failed`
- 重复确认 409，过期 410，非发起人 403

**支持的可执行写操作**

- 订单发货
- 取消订单（含库存回滚）
- 商品上下架
- 按 SKU 改库存并回算总库存

**降级与安全**

- 未配置 `DEEPSEEK_API_KEY`：AI 接口 503，其他功能不受影响
- 输出手机号统一脱敏
- 按账号限流
- 模型/工具异常不污染业务事务

### 5.9 可观测性

| 能力 | 实现 |
| --- | --- |
| 结构化日志 | 单行 JSON：time、level、logger、message、request_id、account_id、method、path、status、cost_ms、client_ip |
| 链路 ID | `X-Request-Id` 透传或生成，响应头回显 |
| 指标 | `GET /metrics`，Prometheus 格式，`/metrics` 与 `/files` 自身不统计 |
| 审计 | 非 GET 的 `/api/admin*` 写操作落 `sys_audit_log`，失败只告警；超管可在「审计日志」页按方法 / 状态 / 日期检索 |
| 异常聚合 | `SENTRY_DSN` 非空启用，`send_default_pii=false` |
| 探针 | `/api/health`、`/api/health/live`、`/api/health/ready` |

---

## 6. 数据模型

### 6.1 表清单（16 张）

| 表 | 说明 | 关键字段 |
| --- | --- | --- |
| `sys_account` | 登录账号 | account（唯一）、password（bcrypt）、name、role（super_admin/admin/user）、phone、status、pwd_changed_at |
| `sys_login_log` | 登录日志 | account、ok、message、ip、created_at |
| `sys_audit_log` | 后台写操作审计 | request_id、account_id、method、path、status、ip、cost_ms |
| `sys_ai_action` | AI 写操作草案 | token（唯一）、account_id、tool、args_json、summary、status、expires_at |
| `sp_category` | 商品分类 | name（唯一）、icon_text、color、sort_no、enabled |
| `sp_product` | 商品主表 | sku（唯一）、name、category_id、price、market_price、stock、sales、off_shelf、tags、services、description |
| `sp_product_image` | 商品图集 | product_id、url、sort_no |
| `sp_product_spec` | 商品规格 | product_id、name、values_json、sort_no |
| `sp_sku` | SKU | product_id、spec_key、price、stock、enabled |
| `sp_cart_item` | 购物车 | account_id、product_id、sku_id、spec_key、qty、checked |
| `sp_order` | 订单主表 | order_no（唯一）、account_id、status、items_amount、discount、amount、coupon_id、收件信息、各阶段时间 |
| `sp_order_item` | 订单明细（快照） | order_id、product_id、sku_id、name、spec、cover、price、market_price、qty |
| `sp_coupon` | 优惠券 | label、threshold、minus、status、start_at、end_at、claimed、used |
| `sp_member` | 会员档案 | account_id（唯一）、level、growth、collect、footprint、points、addresses |
| `sp_shop_setting` | 店铺设置（单行 id=1） | name、slogan、service_phone、free_ship_threshold、shipping_fee、售后天数、库存预警等 |
| `sp_idempotency` | 幂等记录 | scope、key、account_id、payload、created_at；`(scope,key)` 唯一 |

### 6.2 关系

```
sys_account 1 ── 1 sp_member
sys_account 1 ── n sp_cart_item
sys_account 1 ── n sp_order 1 ── n sp_order_item
sp_category 1 ── n sp_product 1 ── n sp_product_image
sp_product  1 ── n sp_product_spec
sp_product  1 ── n sp_sku
sp_coupon   1 ── n sp_order（下单时记录 coupon_id）
```

说明：模型层未强制外键，关联由业务代码维护，便于演示数据与历史数据兼容。

### 6.3 索引

| 索引 | 目的 |
| --- | --- |
| `sp_order(account_id, status, created_at)` | 买家订单列表与超时扫描 |
| `sp_product(category_id, off_shelf, stock)` | 商城列表与筛选 |
| `sys_login_log(account, created_at)` | 登录失败计数 |
| `sp_idempotency(scope, key)` 唯一 | 幂等并发抢占 |
| `sys_account.account` 唯一 | 登录查询 |
| `sp_order.order_no` 唯一 | 订单号查询 |

### 6.4 迁移管理

版本位于 `server-python/migrations/versions/`：

| 版本 | 内容 |
| --- | --- |
| `0001_initial_schema` | 初始 13 张业务表 |
| `0002_idempotency` | 幂等表 |
| `0003_indexes` | 关键复合索引 |
| `0004_audit_log` | 审计日志表 |
| `0005_ai_action` | AI 草案表 |

新增表或字段：

```powershell
cd server-python
uv run alembic revision --autogenerate -m "描述本次变更"
# 人工审阅生成的迁移脚本，确认不会误删数据
uv run alembic upgrade head
```

应用启动时会自动执行 `upgrade head`，无需手工建表。

---

## 7. API 手册

### 7.1 通用约定

- 基础路径：`/api`
- 请求体：JSON，字段 camelCase（`CamelModel` 同时兼容 snake_case）
- 响应：`{code, message, data}`，分页见 5.2
- 鉴权：`Authorization: Bearer <token>`
- 金额：`Decimal` 输出为 JSON 数值
- 时间：ISO 8601
- 订单号：形如 `#SG<时间戳>`，前端拼路径时需 `encodeURIComponent`

### 7.2 登录与账号

| 方法 | 路径 | 鉴权 | 说明 |
| --- | --- | --- | --- |
| POST | `/api/auth/admin/login` | 匿名 | 管理员登录 |
| POST | `/api/auth/user/login` | 匿名 | 买家登录 |
| POST | `/api/auth/login` | 匿名 | 兼容旧版 `loginAs` |
| POST | `/api/auth/register` | 匿名 | 买家注册，成功即登录 |
| GET | `/api/auth/me` | 登录 | 当前账号信息 |
| POST | `/api/auth/logout` | 登录 | 吊销当前票据 |
| POST | `/api/auth/refresh` | 登录 | 吊销旧票据并换发新票据 |
| GET | `/api/admin/accounts` | 超级管理员 | 账号列表（keyword / role / page / size） |
| POST | `/api/admin/accounts` | 超级管理员 | 新建账号（role 支持 super_admin / admin / user） |
| DELETE | `/api/admin/accounts/{id}` | 超级管理员 | 删除账号（不能删自己/最后一个超管或管理员） |
| PATCH | `/api/admin/accounts/{id}/status` | 超级管理员 | 停用 / 启用 |
| PATCH | `/api/admin/accounts/{id}/role` | 超级管理员 | 修改角色（不能改自己、不能降级最后一个超管） |
| PATCH | `/api/admin/accounts/{id}/password` | 超级管理员 | 重置密码（该账号旧会话立即失效） |
| GET | `/api/admin/audit-logs` | 超级管理员 | 审计日志（keyword / method / status / startDate / endDate / page / size） |

登录失败超过阈值返回 429，并锁定 10 分钟。

### 7.3 商城（匿名可访问）

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/api/shop/home` | 首页聚合（分类、热销、特惠、新品、优惠券），带缓存 |
| GET | `/api/shop/filters` | 列表筛选项（分类、品牌、服务、价格区间），带缓存 |
| GET | `/api/shop/products/recommend` | 推荐商品 |
| GET | `/api/shop/products` | 商品列表（keyword / category / price / brand / service / sort / page / size） |
| GET | `/api/shop/products/{productId}` | 商品详情（图集、规格、SKU） |
| GET | `/api/shop/coupons` | 可用优惠券 |
| GET | `/api/shop/login-summary` | 登录页经营数据卡 |

### 7.4 买家（需登录）

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/api/app/cart` | 购物车列表 |
| POST | `/api/app/cart` | 加入购物车 |
| PATCH | `/api/app/cart/check-all` | 全选 / 取消全选 |
| POST | `/api/app/cart/merge` | 登录后合并本地购物车 |
| PATCH | `/api/app/cart/{itemId}` | 修改数量 / 勾选 |
| DELETE | `/api/app/cart/{itemId}` | 删除单项 |
| DELETE | `/api/app/cart` | 清空 |
| POST | `/api/app/orders` | 创建订单（支持 `Idempotency-Key`） |
| GET | `/api/app/orders` | 我的订单列表（status / page / size） |
| GET | `/api/app/orders/{orderNo}` | 订单详情 |
| POST | `/api/app/orders/{orderNo}/pay` | 支付 |
| POST | `/api/app/orders/{orderNo}/receive` | 确认收货 |
| POST | `/api/app/orders/{orderNo}/reorder` | 再次购买 |
| POST | `/api/app/orders/{orderNo}/cancel` | 取消订单 |
| GET | `/api/app/profile` | 个人中心聚合 |
| POST | `/api/app/ai/chat` | AI 购物助手（只读） |

### 7.5 后台（需管理员）

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/api/admin/dashboard` | 仪表盘 |
| GET | `/api/admin/demo/status` | 演示数据统计 |
| POST | `/api/admin/demo/reset` | 重置演示数据 |
| POST | `/api/admin/upload` | 上传商品图片（jpg/png/webp/gif，≤5MB，魔数校验） |
| GET/POST | `/api/admin/categories` | 分类列表 / 新建 |
| PUT/DELETE | `/api/admin/categories/{id}` | 修改 / 删除 |
| PATCH | `/api/admin/categories/{id}/move` | 调整排序 |
| GET/POST | `/api/admin/products` | 商品列表 / 新建 |
| GET/PUT/DELETE | `/api/admin/products/{id}` | 详情 / 修改 / 删除 |
| PATCH | `/api/admin/products/{id}/shelf` | 单个上下架 |
| POST | `/api/admin/products/batch/shelf` | 批量上下架 |
| POST | `/api/admin/products/batch/delete` | 批量删除 |
| GET | `/api/admin/orders` | 订单列表 |
| GET | `/api/admin/orders/{orderNo}` | 订单详情 |
| PATCH | `/api/admin/orders/{orderNo}/ship` | 发货 |
| PATCH | `/api/admin/orders/{orderNo}/urge` | 催付 |
| DELETE | `/api/admin/orders/{orderNo}` | 删除订单 |
| GET/POST | `/api/admin/coupons` | 优惠券列表 / 新建 |
| PATCH | `/api/admin/coupons/{id}/status` | 启用 / 停用 |
| GET | `/api/admin/members` | 会员列表（keyword / level / page / size） |
| PATCH | `/api/admin/members/{accountId}/status` | 启用 / 禁用会员 |
| GET/PUT | `/api/admin/settings` | 读取 / 保存店铺设置 |
| POST | `/api/admin/ai/chat` | AI 运营助手（含草案） |
| POST | `/api/admin/ai/actions/{token}` | 确认 / 取消草案 |

### 7.6 系统与运维

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/api/health` | 服务信息（启动脚本探活） |
| GET | `/api/health/live` | 存活探针 |
| GET | `/api/health/ready` | 就绪探针，数据库不可用返回 503 |
| GET | `/metrics` | Prometheus 指标 |
| GET | `/files/**` | 上传图片静态访问 |

### 7.7 请求示例

登录：

```powershell
curl.exe -X POST http://127.0.0.1:8080/api/auth/user/login `
  -H "Content-Type: application/json" `
  -d '{\"account\":\"13800004210\",\"password\":\"123456\"}'
```

下单（幂等）：

```powershell
curl.exe -X POST http://127.0.0.1:8080/api/app/orders `
  -H "Authorization: Bearer <token>" `
  -H "Idempotency-Key: <uuid>" `
  -H "Content-Type: application/json" `
  -d '{\"receiverName\":\"张三\",\"receiverPhone\":\"13800004210\",\"address\":\"上海市...\",\"couponId\":1}'
```

AI 草案确认：

```powershell
curl.exe -X POST http://127.0.0.1:8080/api/admin/ai/actions/<token> `
  -H "Authorization: Bearer <admin-token>" `
  -H "Content-Type: application/json" `
  -d '{\"approve\":true}'
```

完整契约以 `server-python/docs/openapi.json` 为准，可用 `uv run python scripts/export_openapi.py` 重新导出。

---

## 8. 前端开发指南

### 8.1 路由

路由表在 `src/router/index.js`：

- `/`：用户端，`WebLayout`
- `/login`：用户端登录入口，实际弹登录框
- `/admin/login`：后台登录（独立全屏）
- `/admin/*`：后台，`AdminLayout`，`meta.requiresAuth`
- `/admin/accounts`、`/admin/audit-logs`：`meta.roles: ['super_admin']`，普通管理员访问会被守卫拦回数据概览
- 未登录访问后台 → 跳登录页并带 `redirect`
- 未登录访问用户端受保护页 → 弹登录框并回到目标页
- 404 → 重定向首页

新增页面步骤：

1. 在 `src/views/web` 或 `src/views/admin` 新建 `.vue`
2. 在路由表添加 `component: () => import('@/views/...')` 懒加载
3. 补充 `meta.title`、`meta.nav`（后台侧边栏高亮）、`meta.requiresAuth` / `requiresWebAuth`
4. 需要限定角色时补 `meta.roles`，并在 `AdminLayout.vue` 的 `navs` 里同步 `roles`
5. 页面所需接口写到对应 `src/api/*.js`

### 8.2 状态管理

| Store | 职责 |
| --- | --- |
| `auth` | 后台登录态，localStorage / sessionStorage 双模式 |
| `webAuth` | 买家登录态，localStorage |
| `cart` | 购物车：未登录存 localStorage，已登录走服务端，登录时合并 |
| `ui` | 登录弹窗开关、Toast 等全局 UI 状态 |
| `appearance` | 主题外观配置 |

约定：

- 组件不直接读写 localStorage，统一走 store action
- 登录态只存 token 与最小用户信息，权限判断依赖服务端
- 购物车金额、库存、优惠最终以服务端结算结果为准

### 8.3 请求层

`src/api/http.js`：

```js
const BASE = '/api'

export async function request(path, { method = 'GET', body, token, query } = {}) {
  // 拼 query、设置 Authorization、JSON 序列化
  // code !== 0 或 HTTP 非 2xx → 抛 ApiError
  // 网络异常 → 抛出可操作提示
  return payload?.data ?? null
}
```

新增接口文件模板：

```js
import { request } from './http'

export function getSomething(token, query) {
  return request('/admin/something', { token, query })
}
```

约定：

- 函数返回 `data`，页面不关心 `code/message`
- 错误统一抛 `ApiError`，页面 `try/catch` 后 Toast 提示
- 需要登录的接口显式传 token

### 8.4 组件

- 基础组件放 `components/base`，以 `D` 前缀命名
- 业务组件按端放 `components/web`、`components/admin`
- AI 聊天组件放 `components/ai`
- 组件文件名 PascalCase，模板中多单词命名
- 用户端 AI 浮窗支持拖拽、位置持久化、关闭后保留悬浮球

### 8.5 样式

设计变量在 `src/styles/theme.css`：

```css
:root {
  --brand: #FF5A2D;
  --brand-deep: #E84A1E;
  --ink: #23272B;
  --mut: #7A8188;
  --line: #ECE9E2;
  --bg: #FAF7F2;
  --radius: 14px;
}
```

约定：

- 颜色、圆角、阴影优先用变量，禁止散落魔法值
- 后台样式写 `admin.css`，用户端写 `web.css`，基础控件写 `ui.css`
- 类名 kebab-case
- 页面最小宽度 1200px，PC 优先

### 8.6 前端验收

按项目规则，前端不做 AI 自动点击测试。提交前：

```powershell
pnpm build
```

要求构建通过、无未使用变量、无错误引用；视觉效果由人工验收。

---

## 9. 后端开发指南

### 9.1 新增一个业务模块的标准步骤

以新增 `notice` 公告模块为例：

**第 1 步：定义模型**

`app/db/models/notice.py`：

```python
from datetime import datetime

from sqlalchemy import BigInteger, Boolean, DateTime, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class Notice(Base):
    """公告。"""

    __tablename__ = "sp_notice"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    title: Mapped[str] = mapped_column(String(128), nullable=False)
    content: Mapped[str] = mapped_column(String(1000), nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.now)
```

并在 `app/db/models/__init__.py` 导入与加入 `__all__`，否则 Alembic 检测不到。

**第 2 步：生成迁移**

```powershell
uv run alembic revision --autogenerate -m "add sp_notice"
uv run alembic upgrade head
```

人工检查生成脚本，确认只包含预期变更。

**第 3 步：定义入参**

`app/modules/notice/schemas.py`：

```python
from pydantic import Field

from app.core.schemas import CamelModel


class NoticeRequest(CamelModel):
    title: str = Field(min_length=1, max_length=128)
    content: str = Field(min_length=1, max_length=1000)
    enabled: bool = True
```

**第 4 步：写服务层**

`app/modules/notice/service.py`：只处理业务规则与数据库操作，不感知 HTTP。

**第 5 步：写路由**

```python
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core import response
from app.core.deps import require_admin
from app.db.session import get_db
from app.modules.notice import service
from app.modules.notice.schemas import NoticeRequest

admin_router = APIRouter(
    prefix="/api/admin/notices", tags=["公告"], dependencies=[Depends(require_admin)]
)
shop_router = APIRouter(prefix="/api/shop", tags=["商城"])


@admin_router.get("")
def list_notices(db: Session = Depends(get_db)):
    return response.ok(service.list_all(db))


@admin_router.post("")
def create_notice(request: NoticeRequest, db: Session = Depends(get_db)):
    return response.ok(service.create(db, request), "公告已创建")


@shop_router.get("/notices")
def shop_notices(db: Session = Depends(get_db)):
    return response.ok(service.list_enabled(db))
```

**第 6 步：注册路由**

在 `app/main.py` 导入并加入 `include_router` 列表；顺序上把公开/商城路由放前面，后台路由放后面。

**第 7 步：补测试**

`tests/test_notice.py`，覆盖：

- 未登录访问后台接口 401
- 买家访问后台接口 403
- 参数缺失 400
- 创建成功、列表包含新数据
- 停用后商城不可见

**第 8 步：跑质量门禁**

```powershell
uv run ruff check .
uv run ruff format --check .
uv run mypy
uv run pytest
uv run python scripts/export_openapi.py
```

### 9.2 编码约定

- 分层：`router` 只做参数与响应；`service` 承载业务；`models` 只描述表结构
- 业务错误抛 `BizError("提示语", code)`，禁止直接抛 `Exception`
- 新增请求体继承 `CamelModel`，保证前端 camelCase 可直接反序列化
- 金额全程 `Decimal`，出参经统一序列化转数值，禁止中途 `float()`
- 数据库写操作放在事务内；外部调用（Kafka、AI）不得阻塞主流程
- 并发敏感逻辑用条件 UPDATE，不用“先读后写”
- 公共工具放 `app/support/`，不要散落

### 9.3 配置新增

1. 在 `app/core/config.py` 的 `Settings` 增加字段与默认值
2. 在 `.env.example` 增加同名条目与注释
3. 生产必需项加入 `Settings.validate()`，不合规启动即失败
4. 在本文附录 A 与 `server-python/README.md` 同步

### 9.4 写接口清单检查

新增写接口时逐项确认：

- 是否需要登录 / 管理员
- 是否需要 `Idempotency-Key`
- 是否需要限流
- 是否有状态机或并发约束
- 是否写审计日志（`/api/admin*` 自动记录）
- 是否需要发布领域事件
- 是否需要清理缓存

### 9.5 数据库约定

- 表名：业务表 `sp_` 前缀，系统表 `sys_` 前缀
- 主键：`BigInteger` 自增
- 时间：`DateTime`，默认 `datetime.now`
- 金额：`Numeric(10, 2)`
- 布尔：`Boolean`
- 枚举：用短字符串，中文值需与前端一致
- JSON 字段：仅用于结构不固定的扩展数据（规格值、草案参数、幂等回放）

---

## 10. 测试与质量门禁

### 10.1 后端

```powershell
cd server-python

uv run pytest                 # 全量测试 + 覆盖率（门槛 80%）
uv run pytest tests/test_ai.py -q
uv run ruff check .
uv run ruff format .
uv run mypy
uv run pre-commit install     # 安装提交钩子
```

测试库：`tests/conftest.py` 使用独立库 `shiguang_mall_test`，并强制关闭 Kafka，测试不依赖 Broker。

现有测试文件：

| 文件 | 覆盖 |
| --- | --- |
| `test_auth.py` | 登录、注册、锁定、登出、续期 |
| `test_shop.py` | 首页、列表、详情、筛选 |
| `test_cart_order.py` | 购物车、下单、支付、取消 |
| `test_order_safety.py` | 并发扣减、幂等、超时关单 |
| `test_admin_catalog.py` | 商品 / 分类管理 |
| `test_admin_misc.py` | 账号、会员、设置、上传、审计 |
| `test_super_admin.py` | 超管权限隔离、改角色、重置密码、审计检索 |
| `test_ai.py` | 只读工具、草案、确认、越权、过期 |
| `test_eventbus.py` | 事件信封、发送降级、消费幂等、重试、死信 |
| `test_dlq_replay.py` | 死信过滤与重放重写 |
| `test_cache_guard.py` | 缓存命中、写后失效、限流 |
| `test_observability.py` | JSON 日志、request-id、指标、审计 |
| `test_health.py` | 健康检查 |

### 10.2 前端

```powershell
pnpm build
```

只做构建与静态检查；视觉与交互由人工验收。

### 10.3 CI 门禁

`.github/workflows/ci.yml`：

**后端 job**

1. `uv sync --frozen`
2. `ruff check` + `ruff format --check` + `mypy`
3. `pytest`（覆盖率 ≥ 80%）
4. 死信链路自检（真实 Kafka 服务容器）
5. OpenAPI 契约比对

**前端 job**

1. `pnpm install --frozen-lockfile`
2. `pnpm build`

### 10.4 契约维护

```powershell
cd server-python
uv run python scripts/export_openapi.py          # 更新 docs/openapi.json
uv run python scripts/export_openapi.py --check  # 与快照比对，CI 使用
```

修改接口后必须重新导出，否则 CI 失败。

### 10.5 压测

```powershell
cd mall-vue
uv run python scripts/loadtest.py http://127.0.0.1:8080 20 200
```

覆盖首页、列表、筛选项三条读链路，输出 QPS、P50/P95/MAX、错误率。历史基线：163 QPS / P95 105ms / 0% 错误（单机）。

---

## 11. 部署与运维

### 11.1 生产配置要求

`APP_ENV=prod` 时启动强校验，任一不满足直接退出：

| 项 | 要求 |
| --- | --- |
| `JWT_SECRET` | Base64 解码后 ≥ 32 字节 |
| `MYSQL_PASSWORD` | 非空 |
| `SEED_ENABLED` | 必须为 `false` |

禁止把 `.env` 提交到仓库；生产密钥通过环境变量或配置中心注入。

### 11.2 Docker 部署

```powershell
# 在 mall-vue 目录检查环境，生成独立 .env.demo，再启动本地演示
pwsh -File scripts/demo.ps1 check
pwsh -File scripts/demo.ps1
pwsh -File scripts/demo.ps1 logs
```

编排组件：

| 服务 | 镜像 | 说明 |
| --- | --- | --- |
| `mysql` | mysql:8.4 | utf8mb4，健康检查，数据卷持久化 |
| `redis` | redis:7-alpine | 缓存与限流 |
| `kafka` | apache/kafka:3.9.0 | KRaft，演示宿主机 19092，容器内 29092 |
| `api` | 本地 Dockerfile | 非 root，单工作进程，内置健康检查 |
| `nginx` | nginx:1.27.5-alpine | 镜像内构建前端，反代 `/api`、`/files`，演示入口 18080 |

关键环境变量：

```yaml
MYSQL_HOST: mysql
REDIS_URL: redis://redis:6379/0
KAFKA_BOOTSTRAP_SERVERS: kafka:29092
SERVER_PORT: "8080"
```

停止：

```powershell
pwsh -File scripts/demo.ps1 stop    # 保留数据卷和演示配置
```

### 11.3 Nginx

`deploy/nginx.conf` 要点：

- 静态资源 `/assets/` 30 天强缓存
- `client_max_body_size 6m`
- `/api/(auth|app)/` 写接口限流 30r/m，burst 20
- `/api/` 其余接口反代，`proxy_read_timeout 30s`
- `/files/` 反代后端上传目录
- history 路由回落 `index.html`
- 传递 `X-Real-IP` 与 `X-Forwarded-For`，保证限流取到真实 IP

### 11.4 探针与监控

| 端点 | 用途 |
| --- | --- |
| `/api/health/live` | 存活，进程在即 200 |
| `/api/health/ready` | 就绪，DB 不可用 503 |
| `/metrics` | Prometheus 采集 |

日志为单行 JSON，可直接接入 Loki / ELK；按 `request_id` 串联一次请求。

### 11.5 Kafka 运维

```powershell
# 启动
docker compose up -d kafka

# 手动建 topic（Broker 未开启自动建 topic 时）
docker compose exec kafka /opt/kafka/bin/kafka-topics.sh --bootstrap-server localhost:9092 `
  --create --if-not-exists --topic mall.order.events --partitions 3 --replication-factor 1
docker compose exec kafka /opt/kafka/bin/kafka-topics.sh --bootstrap-server localhost:9092 `
  --create --if-not-exists --topic mall.order.events.dlq --partitions 1 --replication-factor 1

# 查看事件 / 死信
docker compose exec kafka /opt/kafka/bin/kafka-console-consumer.sh `
  --bootstrap-server localhost:9092 --topic mall.order.events --from-beginning
docker compose exec kafka /opt/kafka/bin/kafka-console-consumer.sh `
  --bootstrap-server localhost:9092 --topic mall.order.events.dlq --from-beginning

# 死信预览 / 重放 / 巡检
cd server-python
uv run python scripts/kafka_dlq.py
uv run python scripts/kafka_dlq.py --send --event-id <eventId>
uv run python scripts/kafka_dlq.py --check
```

重放前必须修数据或修代码，否则会再次进入死信。

### 11.6 发布前检查清单

- [ ] `uv run ruff check .`、`ruff format --check`、`mypy`、`pytest` 全绿
- [ ] `pnpm build` 通过
- [ ] `docs/openapi.json` 已更新
- [ ] 新配置项已写入 `.env.example` 与本文附录
- [ ] 生产 `SEED_ENABLED=false`
- [ ] 数据库迁移已审阅，无破坏性变更
- [ ] 死信队列无积压或已处理
- [ ] `/api/health/ready` 正常

---

## 12. 安全设计

### 12.1 已实现

| 风险 | 措施 |
| --- | --- |
| 密码泄露 | bcrypt 哈希存储，出参不含密码 |
| 暴力破解 | 登录失败 5 次锁定 10 分钟 + IP 限流 |
| 票据伪造 | HS256 签名，密钥强度启动校验 |
| 票据滥用 | 每请求回表校验账号状态；停用立即失效 |
| 登出/续期 | jti 吊销名单 |
| 越权 | `require_admin` 统一守卫；买家订单按本人过滤，查他人 404 |
| SQL 注入 | SQLAlchemy 参数化查询，禁止字符串拼 SQL |
| XSS | 前端不做 HTML 注入，AI 输出按纯文本渲染 |
| 文件上传 | 后缀白名单 + 魔数校验 + 5MB 限制 + UUID 重命名 + 按月目录 |
| 敏感信息 | 日志与 AI 输出手机号脱敏；Sentry 关闭 PII |
| 重复提交 | Idempotency-Key + 唯一索引 |
| 超卖 | 条件 UPDATE 原子扣减 |
| AI 误操作 | 写操作草案 + 人工确认 + 单人单次有效 |
| 生产误配置 | 启动 fail-fast |
| 审计追溯 | 后台写操作落 `sys_audit_log` + request-id |

### 12.2 开发红线

- 禁止硬编码密码、密钥、连接串
- 禁止拼接 SQL
- 禁止明文或 MD5 存密码
- 禁止在日志输出完整手机号、身份证、银行卡
- 禁止修改生产配置文件（`.env.production` 等）
- 所有外部输入必须经 Pydantic 校验
- 所有受保护接口必须显式声明 `require_login` / `require_admin`

### 12.3 待增强（明确边界）

- RBAC 权限表（当前三级固定角色足够，仅超管独占账号管理与审计）
- 登录图形验证码（需前端配合）
- HTTPS 证书与 HSTS（部署层补充）
- Grafana 看板与告警规则（需实际环境）

---

## 13. 常见问题与踩坑

### 13.1 启动类

**后端启动报“配置校验失败”**

- 检查 `.env` 是否填写 `MYSQL_PASSWORD`
- `JWT_SECRET` 必须 Base64 编码且解码后 ≥ 32 字节
- `APP_ENV=prod` 时必须 `SEED_ENABLED=false`

**端口被占用**

- 前端默认 5273，后端 8080
- `pwsh -File scripts/start-all.ps1 -Status` 查看 PID，`-Stop` 停止

**MySQL 连接失败**

- 确认服务已启动、账号有建库权限
- 密码含特殊字符时用环境变量注入，避免 URL 解析问题
- 首次启动会自动建库，但不会自动创建 MySQL 用户

**前端请求 404 / 500**

- 确认后端已启动且 `/api/health` 正常
- Vite 代理默认指向 `http://127.0.0.1:8080`，可用 `API_TARGET` 覆盖

### 13.2 业务类

**订单号导致路由失败**

订单号包含 `#` 等字符，前端必须用 `encodeURIComponent` 拼路径；服务端按普通路径参数接收。

**金额出现字符串或精度错误**

- 全链路使用 `Decimal`
- 出参走统一序列化，避免 Decimal 被转成字符串
- 前端展示用 `utils/format.js`，不要在页面里手写 `toFixed`

**并发下超卖**

不要写“先查库存再减库存”，必须使用 `inventory.deduct()` 的条件 UPDATE。

**重复下单 / 重复支付**

前端写接口带上 `Idempotency-Key`；后端确认 `idempotency.run` 包裹。

**订单状态改不动**

先看 `order/state.py` 的合法流转表；新增动作要同时更新 `_TRANSITIONS` 与提示语。

**超时订单没关闭**

- 检查 `ORDER_PAY_TIMEOUT_MINUTES` 是否 ≤ 0
- 定时任务依赖进程存活；单机部署正常，多副本会重复扫描但条件更新保证只关一次

### 13.3 中间件类

**Redis 没配能不能跑**

可以。缓存与限流自动降级为进程内实现，但多副本下计数不共享。

**Kafka 没配会不会影响下单**

不会。未配置时事件总线整体关闭，业务走同步逻辑，只记一条提示日志。

**Kafka 有积压 / 死信**

- 用 `scripts/kafka_dlq.py --check` 巡检
- 先修数据或代码，再 `--send` 重放
- 重放会生成新 `eventId`，否则被幂等记录拦截

**AI 接口返回 503**

未配置 `DEEPSEEK_API_KEY`。配置后重启即可，不影响其他接口。

**AI 草案确认报 409 / 410 / 403**

- 409：已处理或重复确认
- 410：超过 `AI_ACTION_TTL_SECONDS`
- 403：不是发起人

### 13.4 迁移与日志

**Alembic 迁移把日志格式改回默认**

启动迁移时已设置 `skip_logging`，若手工执行 alembic 命令看到日志被覆盖属正常，不影响应用运行。

**mypy 报错但运行正常**

mypy 仅覆盖 `app/core`、`app/jobs`、`app/support`。新增公共代码尽量放这三处之一，或同步调整 `pyproject.toml` 的 `files`。

**CI 契约比对失败**

修改接口后未导出 OpenAPI。执行 `uv run python scripts/export_openapi.py` 并提交 `docs/openapi.json`。

---

## 14. 附录

### 附录 A：配置项全表

| 变量 | 说明 | 默认 |
| --- | --- | --- |
| `APP_ENV` | `dev` / `prod` | dev |
| `SERVER_PORT` | 后端端口 | 8080 |
| `MYSQL_HOST` / `MYSQL_PORT` / `MYSQL_DB` | 数据库地址与库名 | 127.0.0.1 / 3306 / shiguang_mall |
| `MYSQL_USER` / `MYSQL_PASSWORD` | 数据库账号 | root / 空（必填） |
| `JWT_SECRET` | HS256 密钥，Base64 解码 ≥ 32 字节 | 空（必填） |
| `JWT_TTL` | 票据有效期（秒） | 43200 |
| `SEED_ENABLED` | 是否种演示数据 | true |
| `UPLOAD_DIR` | 上传目录 | upload |
| `LOGIN_MAX_FAILS` / `LOGIN_LOCK_MINUTES` | 登录失败阈值与锁定时长 | 5 / 10 |
| `ORDER_PAY_TIMEOUT_MINUTES` | 待付款超时关单（≤0 关闭） | 30 |
| `REDIS_URL` | Redis 连接串，空则内存降级 | 空 |
| `CACHE_TTL_SECONDS` | 商城读缓存 TTL | 60 |
| `LOGIN_LIMIT_PER_MINUTE` | 登录/注册每 IP 每分钟上限 | 20 |
| `ORDER_LIMIT_PER_MINUTE` | 下单每 IP 每分钟上限 | 30 |
| `JOB_INTERVAL_SECONDS` | 定时任务间隔（最小 10） | 60 |
| `LOG_LEVEL` | 日志级别 | INFO |
| `SENTRY_DSN` | Sentry 地址，空则关闭 | 空 |
| `KAFKA_BOOTSTRAP_SERVERS` | Kafka 地址，空则关闭事件总线 | 空 |
| `KAFKA_TOPIC_ORDER_EVENTS` | 订单事件 topic | mall.order.events |
| `KAFKA_CONSUMER_GROUP` | 消费组 | mall-order-worker |
| `KAFKA_TOPIC_DLQ` | 死信 topic | mall.order.events.dlq |
| `KAFKA_MAX_RETRIES` | 消费重试次数 | 3 |
| `KAFKA_RETRY_BACKOFF_SECONDS` | 首次重试等待，后续 ×3 | 1 |
| `DEEPSEEK_API_KEY` | DeepSeek 密钥，空则 AI 503 | 空 |
| `DEEPSEEK_BASE_URL` | OpenAI 兼容地址 | https://api.deepseek.com/v1 |
| `DEEPSEEK_MODEL` | 模型名 | deepseek-chat |
| `AI_MAX_STEPS` | 单轮工具调用上限 | 4 |
| `AI_TIMEOUT_SECONDS` | 模型超时（秒） | 30 |
| `AI_LIMIT_PER_MINUTE` | 每账号每分钟问答上限 | 20 |
| `AI_ACTION_TTL_SECONDS` | 草案有效期（秒，最小 30） | 300 |

### 附录 B：命令速查

```powershell
# 前端
pnpm install
pnpm dev
pnpm build
pwsh -File scripts/start-all.ps1 [-Status|-Stop]

# 后端
cd server-python
uv sync
uv run uvicorn app.main:app --port 8080
uv run pytest
uv run ruff check .
uv run ruff format .
uv run mypy
uv run alembic upgrade head
uv run alembic revision --autogenerate -m "描述"
uv run python scripts/export_openapi.py [--check]
uv run python scripts/ai_smoke.py
uv run python scripts/kafka_dlq.py [--send --event-id <id>] [--check]

# 容器
docker compose up -d --build
docker compose logs -f api
docker compose down [-v]
```

### 附录 C：AI 工具清单

| 端 | 工具 | 类型 | 说明 |
| --- | --- | --- | --- |
| 买家 | `search_products` | 只读 | 按关键词查商品 |
| 买家 | `list_my_orders` | 只读 | 查本人订单列表 |
| 买家 | `get_my_order` | 只读 | 查本人订单详情，他人订单 404 |
| 管理员 | `admin_search_orders` | 只读 | `phone` 精确匹配买家账号；`keyword` 只匹配订单号与收件人 |
| 管理员 | `admin_search_products` | 只读 | 后台商品检索 |
| 管理员 | `admin_lookup_member` | 只读 | 会员检索，手机号脱敏 |
| 管理员 | `propose_ship_order` | 草案 | 发货 |
| 管理员 | `propose_cancel_order` | 草案 | 取消订单并回滚库存 |
| 管理员 | `propose_update_product_status` | 草案 | 上下架 |
| 管理员 | `propose_update_stock` | 草案 | 按 SKU 改库存并回算总库存 |

### 附录 D：术语表

| 术语 | 含义 |
| --- | --- |
| 买家 / 用户端 | `role=user` 的账号，使用 PC 商城 |
| 管理员 / 后台 | `role=admin` 的账号，使用运营后台 |
| 草案 | AI 生成的待确认写操作记录，存 `sys_ai_action` |
| 死信 DLQ | 重试耗尽后仍失败的事件投递目标 |
| 惰性关单 | 读取订单时判断超时并关闭，作为定时任务兜底 |
| 契约 | `docs/openapi.json` 记录的接口结构快照 |
| 事件信封 | `{eventId, type, occurredAt, payload}` |

### 附录 E：相关文档

| 文档 | 位置 |
| --- | --- |
| 前端说明 | `mall-vue/README.md` |
| 后端说明 | `server-python/README.md` |
| 工程化改造清单 | `mall-vue/docs/engineering-checklist.md` |
| 接口契约 | `server-python/docs/openapi.json` |
| Java 对照后端 | `server-java/README.md` |

---

> 本文档与代码同步维护。发现文档与实现不一致时，以代码为准，并提 PR 修正本文。
