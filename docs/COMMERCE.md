# 商城业务与联调手册

启动方式、配置和演示账号见 [项目首页](../README.md)。以下脚本涉及数据变更，请在独立测试环境执行。

## 登录与账号管理（FastAPI + MySQL）

服务入口是 `server-python/app/main.py`。启动时通过 Alembic 执行数据库迁移，按配置加载演示数据。

| 目录或文件 | 职责 |
|---|---|
| `app/modules/auth/` | 登录、注册、当前账号、退出和刷新票据 |
| `app/modules/account/` | 超级管理员管理账号、角色、状态和密码 |
| `app/core/deps.py` | 校验登录态和访问权限 |
| `app/core/security.py` | JWT 签发与验证、密码哈希 |
| `app/db/models/`、`migrations/` | SQLAlchemy 模型与 Alembic 迁移 |

| 能力 | 接口 | 说明 |
|---|---|---|
| 管理员登录 | `POST /api/auth/admin/login` | 非管理员账号会被拒绝 |
| 买家登录 | `POST /api/auth/user/login` | 管理员账号会被拒绝 |
| 买家注册（新建账号） | `POST /api/auth/register` | 商城登录弹窗的「注册」tab；成功即登录 |
| 超级管理员新建账号 | `POST /api/admin/accounts` | 可建管理员或买家，密码≥6 位 |
| 账号列表 | `GET /api/admin/accounts?keyword=&role=&page=` | 支持搜索、角色筛选、分页 + 统计 |
| **删除账号** | `DELETE /api/admin/accounts/{id}` | 不能删自己；不能删掉最后一个管理员 |
| 停用 / 启用 | `PATCH /api/admin/accounts/{id}/status` | 停用后旧票据立即失效、无法登录 |

安全实现要点：
- 密码只存 BCrypt 哈希，出参 VO 不含密码字段
- 后端使用 HS256 JWT，受保护接口通过 FastAPI 依赖校验账号状态和权限。
- 管理员和买家使用独立登录入口，兼容入口 `POST /api/auth/login` 通过 `loginAs` 区分身份。
- **失败锁定**：同一账号 10 分钟内失败 5 次 → 锁定 10 分钟（HTTP 429），计数来自 `sys_login_log`
- **防账号枚举**：账号不存在与密码错误统一返回「账号或密码不正确」
- **前端不存凭据**：登录页/弹窗不预填、不显示任何测试账号，也不提供「一键填入」

账号管理和审计日志仅超级管理员可访问。详见 [后端文档](../server-python/README.md)。

## 两端登录与切换

| | 入口 URL | 形式 | 登录态 key |
|---|---|---|---|
| 管理员 | `/admin/login` | 独立全屏页面（设计稿里的登录页） | `sg_admin_token` |
| 买家 | `/login` | 落到首页并自动弹出登录框；顶栏「登录」「去结算」、访问 `/mine` `/orders` 也会弹 | `sg_web_token` |

- 两端登录态**互相独立**：只登录后台时商城仍显示「登录」，反之亦然；后端按 `role` 分别校验。
- 切换入口：后台登录页底部有「← 前往商城首页 · 买家登录」；商城页脚右侧有「商家登录 →（+ 未登录时的「买家登录」）」。
- `/login` 已登录会直接跳到 `/mine`；`/admin/login` 已登录会直接跳到 `/admin/dashboard`。
- 需要登录的买家页面（`/mine`、`/orders`、`/orders/:orderNo`）被拦截时会记住目标地址，**登录成功后自动回到那一页**，而不是丢回首页。

## 当前进度

| 阶段 | 内容 | 状态 |
|---|---|---|
| 0 | 脚手架 + 设计系统迁移 + 路由 + 布局 + mock 数据层 | ✅ |
| 1 | 后台登录页（可交互、校验、loading、记住登录态、路由守卫） | ✅ |
| 2 | 用户端 5 页：首页 / 列表 / 详情 / 购物车 / 个人中心 | ✅ |
| 3 | 后台仪表盘：KPI + 14 天折线 + 分类环形 + 待处理订单 + 热销 Top5 | ✅ |
| 4 | 后台商品管理 / 新增编辑商品 / 订单管理 | ✅ |
| 5 | 后台用户管理 / 分类管理 / 营销中心 / 设置 | ✅ |
| 6 | **后端迁移**：登录账号 ✅ · 分类/商品 + 上传 ✅ · 订单/购物车/结算/优惠券 ✅ · 会员/仪表盘 ✅ · 设置 ✅ · 删除 src/mock ✅ | ✅ |
| 7 | **买家订单流转**：我的订单（6 状态页签）/ 订单详情 / 支付 → 发货 → 收货 / 取消 / 再来一单 | ✅ |

后台侧栏根据当前账号角色显示可访问的页面。

## 目录

```
server-python/      Python 后端（FastAPI + SQLAlchemy 2.0 + MySQL），当前运行版本，见 server-python/README.md
server-java/        Java 后端（Spring Boot 3 + MySQL），对照实现，见 server-java/README.md
src/
├─ api/            http.js（统一 fetch 封装 + 上传）/ authApi / accountsApi / shopApi
│                  adminCatalogApi / cartApi / orderApi / couponApi / dashboardApi
│                  memberApi / settingsApi
├─ styles/          设计系统，来自设计稿 styles.css 的四段拆分
│  ├─ theme.css     变量、重置、通用控件（.tag / .btn-primary / .g-price）
│  ├─ admin.css     后台：侧栏、topbar、KPI、表格、表单、图表
│  ├─ web.css       用户端：顶部导航、banner、商品卡、详情、购物车、个人中心
│  ├─ ui.css        交互层补充：骨架屏、空态、Toast、登录弹窗、批量条、详情抽屉、订单卡片
│  └─ index.css     入口（按顺序 @import）
├─ components/
│  ├─ base/         Icon / DCheck / DStepper / DPagination / Toast
│  ├─ admin/        LineChart（手写 SVG 折线）/ DonutChart（conic-gradient 环形）
│  └─ web/          ProductCard / WebLoginModal（含注册 tab）
├─ layouts/         AdminLayout（侧栏 + topbar + 页面操作插槽）、WebLayout（顶栏 + 促销条 + 页脚）
├─ router/          路由表 + 后台守卫 + 用户端登录守卫（登录后回跳原页面）
├─ stores/          Pinia
│  ├─ auth.js       后台登录态（admin 或 super_admin；记住登录态可选 localStorage/sessionStorage）
│  ├─ webAuth.js    买家登录态（role=user）+ 注册
│  ├─ cart.js       购物车（服务端购物车 + 游客本地暂存，登录后合并）
│  └─ ui.js         Toast + 登录弹窗状态（含登录后跳转目标）
├─ utils/           format.js（金额/日期/库存文案等格式化）
└─ views/
   ├─ admin/        Login / Dashboard / ProductList / ProductForm / OrderList
   │                Users / Accounts / Categories / Marketing / Settings
   └─ web/          Home / ProductList / ProductDetail / Cart / Mine / Orders / OrderDetail
```

## 后台实现要点

| 页面 | 设计稿 → 现在 |
|---|---|
| 仪表盘 | KPI、14 天折线、分类占比、待处理订单、热销 Top5 全部由 `GET /api/admin/dashboard` 聚合真实订单算出（折线可切「销售额 / 订单量」两种口径，悬停显示某天数值；环形图按占比拼 `conic-gradient`）；「今日」类指标按订单 `created_at` 统计 |
| 商品管理 | 顶栏搜索 + 分类/状态/排序筛选 + 分页；行内上下架与删除；勾选后出现批量上架/下架/删除；筛选条件同步 URL；状态由 `off_shelf` + `stock` 派生（在售 / 低库存 / 缺货 / 已下架） |
| 新增/编辑商品 | 必填校验（名称/分类/售价/库存，错误红框 + 文案）；图片**真上传**（`POST /api/admin/upload` 落盘 → `/files/**` 回显）；规格行动态增删；SKU 独立价格库存；保存走 `POST/PUT /api/admin/products` |
| 订单管理 | 6 个状态页签带实时计数；按状态筛选 + 搜索 + 分页；发货（`PATCH .../ship`，计数联动）、催付、查看物流、详情抽屉、导出提示 |
| 用户管理 | 12 位会员按消费额排序；顶栏搜索 + 等级筛选 + 分页；启用/禁用；详情抽屉（成长值、订单数、消费额、活跃时间）——订单数与消费额由订单表实时聚合 |
| 分类管理 | 分类带商品数统计；新增/编辑弹窗；上移下移排序；启停用；有商品时删除会被后端拦下 |
| 营销中心 | 优惠券列表带已领/已用与核销率进度条；新建券（门槛、优惠、有效期，门槛小于优惠会被校验拦下）；启停用 |
| 设置 | 店铺信息 / 交易设置 / 售后与库存三组配置；改动后顶栏出现「有未保存的修改」，保存走 `PUT /api/admin/settings` 并做非空校验；末尾「演示数据」卡片看各表数据量并可一键重置 |
| **账号管理**（新增） | 走真实后端：登录账号列表（角色/状态/创建时间）、搜索 + 角色筛选、新建账号（可建管理员或买家）、停用启用、**删除账号**；本人行带「本人」标记，删除自己会被前后端双重拦下 |

后台页面级按钮（新增商品 / 导出订单 / 取消 / 保存 / 新增分类 / 新建优惠券 / 保存设置）通过 `Teleport` 注入 topbar 的 `#tb-actions-extra`，位置与设计稿一致。

## 用户端实现要点

| 页面 | 设计稿 → 现在 |
|---|---|
| 首页 | 轮播 Banner（3 张自动播放 / 箭头 / 圆点 / 悬停暂停）+ 分类入口 + **限时特惠**（倒计时 + 4 件）+ **新品首发**（4 件）+ **优惠券区** + 热门推荐（8 件）+ **为你推荐（换一批）**；每个区块独立骨架屏，整页加载失败可重试 |
| 列表 | 分类、价格区间、品牌、服务四组筛选 + 综合/销量/价格(升降)/新品排序 + 分页 + 网格/列表视图，**全部同步到 URL query** |
| 详情 | 图集切换；规格 chips（「降噪 Pro +¥100」影响价格）；数量受库存限制；加购/立即购买/收藏；猜你喜欢 |
| 购物车 | 勾选 + 全选（失效商品禁选置灰）、数量改小计、删除、移入收藏、优惠券按门槛自动匹配、空车态；未登录结算弹登录框 |
| 个人中心 | 用户卡 + 数据概览 + 订单状态计数（由订单实时统计）+ 订单列表 + 服务入口；未登录被守卫拦到首页并弹登录框，**登录后自动回到原页面** |
| **我的订单** | 6 个状态页签（全部/待付款/待发货/待收货/已完成/已取消，前三个带实时计数）同步 URL query；订单卡片按状态给不同操作：去支付（模拟支付弹窗）/取消订单/提醒发货/查看物流/确认收货/再来一单/订单详情 |
| **订单详情** | 状态条（已取消转灰）+ 四步时间线（下单→付款→发货→收货，取消单变两步）+ 商品明细 + 收货信息 + 金额明细；操作按钮与列表页一致 |

## 订单流转（买家 ↔ 商家）

```
下单 ──► 待付款 ──(买家去支付)──► 待发货 ──(商家发货)──► 已发货 ──(买家确认收货)──► 已完成
           │                        │                      │
           └────(买家取消)────► 已取消 ◄────(买家取消)───────┘   ← 取消会回滚库存与销量
```

| 环节 | 买家端（`/orders`、`/orders/:orderNo`） | 商家端（`/admin/orders`） |
|---|---|---|
| 下单 | 购物车勾选 → 结算，写 `sp_order` + `sp_order_item`，扣 `sp_sku`/`sp_product` 库存并累加销量 | — |
| 付款 | 「去支付」弹窗（**模拟支付**，不接真实支付渠道）→ `POST /api/app/orders/{no}/pay` | 列表出现「待发货」 |
| 发货 | 列表显示为「待收货」 | 「发货」按钮 → `PATCH /api/admin/orders/{no}/ship` |
| 收货 | 「确认收货」→ `POST .../receive`，订单进「已完成」，可「再来一单」 | — |
| 取消 | 待付款/待发货可取消 → `POST .../cancel`，库存与销量退回 | 已取消单只读 |

- 库里的状态是 `待付款 / 待发货 / 已发货 / 已完成 / 已取消`，**买家端把「已发货」显示成「待收货」**，接口用 `?status=待收货` 时后端自动映射。
- 买家所有订单接口都按 `account_id` 校验归属，别人的单一律 404（不泄露是否存在）；状态不符返回 400（如重复付款、未发货就收货）。
- 后台「删除订单」会保留买家侧快照语义：未发货的删单同样把库存还回去。

## 约定

- **数据只走后端**：页面 → `src/api/*` → `/api/*` → `server-python/`（FastAPI + MySQL）。前端没有 mock、没有本地数据库快照，`src/mock/` 已删除（格式化工具迁到 `src/utils/format.js`）。
- **接口统一形态**：成功 `{ code: 0, message: 'ok', data }`；分页 `{ list, total, page, size, pages, summary }`；业务失败 `code` 与 HTTP 状态码一致（400 参数/状态不符、401 未登录、403 无权限、404 不存在、429 登录锁定）。`src/api/http.js` 一处解包，后端没起时提示「请先执行 pnpm server:python」。
- **权限在服务端**：`/api/admin/**` 需 `admin 或 super_admin`，`/api/app/**` 需登录，买家只能操作自己的数据（越权按 404 处理）。前端守卫只是体验层，不做安全边界。
- **登录态分离**：后台 `sg_admin_token`、买家 `sg_web_token`，两套互不影响；前端只存票据，不存密码。
- **样式不重写**：直接复用设计稿类名（`.gcard`、`.cs-row`、`.data-table`、`.kpi` …），只在组件里补交互态（`:focus-within`、`.err`、`:disabled`、骨架屏、订单卡片）。
- **金额口径**：金额一律 `BigDecimal` 存取、DB 用 `DECIMAL(10,2)`，接口按数字输出，计算（合计/优惠/实付）全在服务端完成，前端只做展示格式化。

## 测试（纯 Node，无测试框架）

在两个终端分别启动后端和前端。UI 脚本还需要一个带调试端口的无头 Chrome：

```bash
pnpm server:python
pnpm dev
chrome --headless=new --remote-debugging-port=9222 --user-data-dir=%TEMP%\sg-chrome about:blank
```

接口测试（不需要浏览器）：

```bash
node scripts/smoke-auth-api.mjs          # 登录 / 账号 38 项
node scripts/smoke-products-api.mjs      # 商品 / 分类 / 上传 59 项
node scripts/smoke-cart-order-api.mjs    # 购物车 / 下单 / 后台订单 33 项
node scripts/smoke-buyer-order-api.mjs   # 买家付款→发货→收货→取消→再来一单 36 项
node scripts/smoke-dashboard-api.mjs     # 仪表盘 / 会员 35 项
node scripts/smoke-settings-api.mjs      # 设置 / 演示数据 21 项
node scripts/smoke-persist.mjs           # MySQL 持久化 13 项
```

UI 测试（走 CDP 驱动真实页面）：

```bash
node scripts/smoke-entry.mjs     # 两端登录入口与切换 19 项
node scripts/smoke-login.mjs     # 后台登录 + 守卫 30 项
node scripts/smoke-accounts.mjs  # 账号管理 UI + 真实登录 20 项
node scripts/smoke-web.mjs       # 用户端全链路 85 项
node scripts/smoke-buyer-orders.mjs   # 我的订单 / 支付弹窗 / 确认收货 55 项
node scripts/smoke-admin.mjs     # 后台商品 / 订单 / 仪表盘 58 项
node scripts/smoke-admin2.mjs    # 后台用户 / 分类 / 营销 / 设置 38 项
```

覆盖：登录成功/失败/角色越界、票据与权限、注册、建号删号（含护栏）、停用后失效、商品图集/SKU/上传、筛选搜索排序分页、规格改价、加购与徽标联动、购物车金额、下单扣库存与满减、**买家付款→商家发货→确认收货→取消→再来一单**、跨端联动，以及布局尺寸/配色与设计稿的一致性核对。共 14 套、540 项。

> 这些脚本会动真实数据库，所以每个脚本开跑时都会 `POST /api/admin/demo/reset` 把订单/购物车/优惠券恢复成种子状态，断言也写成「相对基线」而不是写死数字；账号/分类相关脚本用带时间戳的临时数据并在结束时清理，不会污染演示环境。UI 脚本需要先起无头 Chrome（9222）。
