# 拾光市集 · Java 对照后端（Spring Boot 3 + MySQL）

当前开发和部署使用 [Python 主后端](../server-python/README.md)。本目录保留历史实现，覆盖以下业务：登录 / 账号、分类、商品（SKU / 图集 / 上传）、购物车、订单（含买家付款 / 收货 / 取消）、优惠券、会员、仪表盘、店铺设置。前端 `src/mock/` 已删除，没有 mock 兜底。

分层是同一套骨架（`controller / service / impl / dto / entity / mapper`），加新模块照着 account 抄即可，见文末「怎么加一个新业务模块」。

## 运行

```bash
# 1) 确认 MySQL 已启动（默认 127.0.0.1:3306）
# 2) 设置 MYSQL_PASSWORD 和 JWT_SECRET 环境变量后启动服务
mvn -q -DskipTests spring-boot:run      # 或 npm run server:java
# 或者打成 jar
mvn -q -DskipTests package && java -jar target/mall-server-1.0.0.jar
```

启动后：http://127.0.0.1:8080/api/health

首次启动会自动：
1. 用 `createDatabaseIfNotExist=true` 建库 `shiguang_mall`
2. 执行 `src/main/resources/db/schema.sql` 建表（13 张表，全部 `IF NOT EXISTS`，可重复执行）
3. 表里没数据时种入演示数据：
   - 账号：管理员 `admin@shiguang.com / admin123`，买家 `13800004210 / 123456` 等 12 位（密码统一 `123456`）
   - 分类 6 个、商品 16 件（含图集 / 规格 / SKU）、订单 8 笔（时间按「今天往前推 N 天」生成）、优惠券 4 张
   - 买家账号与 `sp_member` 会员档案一一对应（`MemberSeeder` 会自动补齐缺失的档案）

> 演示数据只在表为空时种入；想恢复初始状态可用 `POST /api/admin/demo/reset`（重置订单/购物车/券）或直接 `DROP DATABASE shiguang_mall` 后重启。

### 可覆盖的配置（环境变量）

| 变量 | 默认值 | 说明 |
|---|---|---|
| `MYSQL_HOST` / `MYSQL_PORT` | `127.0.0.1` / `3306` | 数据库地址 |
| `MYSQL_DB` | `shiguang_mall` | 库名 |
| `MYSQL_USER` / `MYSQL_PASSWORD` | `root` / 必填 | 账号密码 |
| `SERVER_PORT` | `8080` | 服务端口 |
| `JWT_SECRET` | 必填 | Base64 解码后至少 32 字节 |
| `JWT_TTL` | `43200`（12 小时） | 票据有效期 |
| `SEED_ENABLED` | `true` | 是否种入演示数据 |
| `UPLOAD_DIR` | `upload` | 上传图片落盘目录（相对运行目录），经 `/files/**` 访问 |
| `LOGIN_MAX_FAILS` | `5` | 锁定窗口内允许的最大失败次数 |
| `LOGIN_LOCK_MINUTES` | `10` | 失败锁定窗口与锁定时长（分钟） |

## 目录结构

```
server-java/
├─ pom.xml
└─ src/main/
   ├─ java/com/shiguang/mall/
   │  ├─ MallApplication.java          启动类（@MapperScan 扫 modules.**.mapper）
   │  ├─ common/                       Result / PageResult / PageResponse / BizException / 全局异常
   │  ├─ config/                       WebConfig（拦截器 + CORS + /files/** 静态映射）、MybatisPlusConfig、JwtProperties
   │  ├─ security/                     JwtUtil、LoginAccount、UserContext、AuthInterceptor
   │  ├─ bootstrap/                    AccountSeeder / ProductSeeder(@2) / OrderSeeder(@3) / MemberSeeder(@4)
   │  └─ modules/
   │     ├─ auth/                      登录 / 注册 / me（管理员与买家入口分开）
   │     ├─ account/                   账号管理（后台建号、删号、启停用）
   │     ├─ category/                  分类
   │     ├─ product/                   商品 + 图集 + 规格 + SKU + 图片上传
   │     ├─ cart/                      购物车（服务端存 sp_cart_item）
   │     ├─ order/                     下单结算 + 后台订单 + 买家付款/收货/取消/再来一单
   │     ├─ coupon/                    优惠券（前台领取列表 + 后台管理）
   │     ├─ member/                    会员档案
   │     ├─ setting/                   店铺设置（单行表）
   │     └─ system/                    Health / Dashboard / DemoReset
   └─ resources/
      ├─ application.yml
      └─ db/schema.sql                 13 张表（见下）
```

数据表：`sys_account`、`sys_login_log`、`sp_category`、`sp_product`、`sp_product_image`、`sp_product_spec`、`sp_sku`、`sp_cart_item`、`sp_order`、`sp_order_item`、`sp_coupon`、`sp_member`、`sp_shop_setting`。

## 接口一览

统一响应：`{ "code": 0, "message": "ok", "data": ... }`，`code != 0` 时 HTTP 状态码与 code 一致。

| 方法 | 路径 | 权限 | 说明 |
|---|---|---|---|
| GET | `/api/health` | 匿名 | 健康检查 |
| POST | `/api/auth/admin/login` | 匿名 | 后台管理员登录（服务端强制 role=admin） |
| POST | `/api/auth/user/login` | 匿名 | 商城买家登录（服务端强制 role=user） |
| POST | `/api/auth/login` | 匿名 | 兼容入口，角色由 `loginAs` 决定 |
| POST | `/api/auth/register` | 匿名 | 买家自助注册，返回票据 |
| GET | `/api/auth/me` | 登录 | 当前账号信息 |
| GET | `/api/admin/accounts` | 管理员 | `keyword`、`role`、`page`、`size`，返回分页 + summary |
| POST | `/api/admin/accounts` | 管理员 | 新建账号（可建管理员或买家） |
| DELETE | `/api/admin/accounts/{id}` | 管理员 | 删除账号 |
| PATCH | `/api/admin/accounts/{id}/status` | 管理员 | `{status: '正常' \| '已禁用'}` |

### 阶段 1：分类 + 商品

| 方法 | 路径 | 权限 | 说明 |
|---|---|---|---|
| GET | `/api/shop/home` | 匿名 | 首页一次取回：分类 + 热门 8 + 限时特惠 4（`tags` 含「特价」，不足用低价补齐）+ 新品 4 + 可用优惠券 |
| GET | `/api/shop/filters` | 匿名 | 列表页筛选选项（分类/品牌/服务/价格区间） |
| GET | `/api/shop/products` | 匿名 | `keyword`、`category`（分类名）、`price`（`200-499`）、`brand`、`service`、`tag`（角标：特价/热卖/新品）、`sort`（`sales`/`price-asc`/`price-desc`/`new`/`random`）、`page`、`size` |
| GET | `/api/shop/products/{id}` | 匿名 | 详情（图集/规格/SKU）+ 猜你喜欢 4 件；已下架返回 404 |
| GET | `/api/shop/products/recommend` | 匿名 | `size`、`excludeId` |
| GET | `/api/admin/products` | 管理员 | `keyword`、`categoryId`、`status`（在售/低库存/缺货/已下架）、`sort`、`page`、`size` + summary |
| GET | `/api/admin/products/{id}` | 管理员 | 商品详情（含 SKU） |
| POST | `/api/admin/products` | 管理员 | 新建（可带 `images`/`specs`/`skus`） |
| PUT | `/api/admin/products/{id}` | 管理员 | 编辑（图集/规格/SKU 全量替换） |
| DELETE | `/api/admin/products/{id}` | 管理员 | 删除（连带图集/规格/SKU） |
| PATCH | `/api/admin/products/{id}/shelf` | 管理员 | 上下架切换 |
| POST | `/api/admin/products/batch/shelf` | 管理员 | `{ids:[], offShelf:true}` 批量上下架 |
| POST | `/api/admin/products/batch/delete` | 管理员 | `{ids:[]}` 批量删除 |
| POST | `/api/admin/upload` | 管理员 | `multipart/form-data` 单图上传（jpg/png/webp，≤5MB），返回 `{url, name}`；文件落在 `mall.upload.dir`，经 `/files/**` 访问 |
| GET | `/api/admin/categories` | 管理员 | 分类列表（带商品数）+ summary |
| POST | `/api/admin/categories` | 管理员 | 新建分类 |
| PUT | `/api/admin/categories/{id}` | 管理员 | 编辑分类（改名不影商品，按 id 关联） |
| PATCH | `/api/admin/categories/{id}/move` | 管理员 | `?dir=-1` 上移 / `1` 下移 |
| DELETE | `/api/admin/categories/{id}` | 管理员 | 删除（分类下有商品时拒绝） |

商品数据模型（规范化）：
- `sp_product` 主体 + `sp_product_image` 图集 + `sp_product_spec` 规格属性（JSON 可选值含加价）+ `sp_sku` 规格组合（独立价格与库存）
- 保存时：传 `skus` 就以 SKU 为准（**售价取最低 SKU 价、库存取各 SKU 之和**）；不传则自动生成一条 `默认` SKU
- 状态不落库，由 `off_shelf` + `stock` 派生：已下架 / 缺货 / 低库存(<100) / 在售
- 买家注册即建会员档案（`sp_member`）；删除买家账号时连带清理会员档案与购物车，订单保留快照用于对账

### 阶段 2：购物车 / 订单 / 优惠券（买家需登录）

| 方法 | 路径 | 权限 | 说明 |
|---|---|---|---|
| GET | `/api/app/cart` | 买家 | 购物车列表（含失效标记与 SKU 库存） |
| POST | `/api/app/cart` | 买家 | `{productId, skuId / spec, qty}`，同 SKU 合并数量 |
| PATCH | `/api/app/cart/{id}` | 买家 | `{qty?, checked?}` |
| DELETE | `/api/app/cart/{id}` / `/api/app/cart` | 买家 | 删单行 / 删选中 |
| PATCH | `/api/app/cart/check-all?checked=` | 买家 | 全选/反选 |
| POST | `/api/app/cart/merge` | 买家 | 登录后合并游客本地购物车 |
| POST | `/api/app/orders` | 买家 | 下单（事务：校验库存 → 算最优券 → 扣 SKU/商品库存 → 写明细 → 清购物车） |
| GET | `/api/app/orders?status=` | 买家 | 我的订单（全部 / 待付款 / 待发货 / 待收货 / 已完成 / 已取消；待收货映射到库里的「已发货」） |
| GET | `/api/app/orders/{orderNo}` | 买家 | 订单详情（只能查自己的，越权按 404 处理） |
| POST | `/api/app/orders/{orderNo}/pay` | 买家 | 付款：待付款 → 待发货，写 `paid_at` |
| POST | `/api/app/orders/{orderNo}/receive` | 买家 | 确认收货：已发货 → 已完成，写 `finished_at` |
| POST | `/api/app/orders/{orderNo}/cancel` | 买家 | 取消：待付款/待发货 → 已取消，回滚库存与销量，写 `canceled_at` |
| POST | `/api/app/orders/{orderNo}/reorder` | 买家 | 再来一单：明细按 SKU 重新加购（下架商品跳过），返回加入件数 |
| GET | `/api/app/profile` | 买家 | 个人中心（账号 + 订单状态计数 + 最近 3 单） |
| GET | `/api/shop/coupons` | 匿名 | 可用的进行中优惠券 |
| GET | `/api/admin/orders` | 管理员 | `status`/`keyword`/分页 + 各状态计数 |
| GET | `/api/admin/orders/{orderNo}` | 管理员 | 订单详情 |
| PATCH | `/api/admin/orders/{orderNo}/ship` | 管理员 | 发货（待发货 → 已发货） |
| PATCH | `/api/admin/orders/{orderNo}/urge` | 管理员 | 催付（演示只回执） |
| DELETE | `/api/admin/orders/{orderNo}` | 管理员 | 删除订单（未发货会把库存还回去） |
| GET/POST | `/api/admin/coupons` | 管理员 | 券列表（含核销统计）/ 新建 |
| PATCH | `/api/admin/coupons/{id}/status` | 管理员 | 启停用 |
| POST | `/api/admin/demo/reset` | 管理员 | 重置演示订单/购物车/优惠券 |

购车结算规则：满减按「门槛 ≤ 商品合计」中优惠最大的一张自动匹配；下单同时扣 `sp_sku.stock` 与 `sp_product.stock`，并累加销量。

买家订单状态机：`待付款 →（买家支付）待发货 →（商家发货）已发货 →（买家确认收货）已完成`；`待付款/待发货` 可由买家取消并退回库存，`已完成` 与 `已取消` 是终态。所有买家接口都会用 `account_id` 校验归属，越权一律 404。

### 阶段 3：会员 + 仪表盘

| 方法 | 路径 | 权限 | 说明 |
|---|---|---|---|
| GET | `/api/admin/dashboard` | 管理员 | KPI + 14 天趋势 + 分类占比 + 待处理订单 + 热销 Top5 |
| GET | `/api/admin/members` | 管理员 | `keyword`/`level`/分页；订单数与消费额由订单表聚合 |
| PATCH | `/api/admin/members/{id}/status` | 管理员 | 启用/禁用会员账号（复用 `sys_account.status`） |
| GET | `/api/shop/login-summary` | 匿名 | 登录页左侧数据卡（今日销售额 + 订单处理率） |

`sp_member` 与 `sys_account` 一对一，存等级/成长值/收藏/足迹/积分/地址；会员列表的**订单数、消费额**来自 `sp_order` 实时聚合，不是写死的数字。
仪表盘的「今日/近 14 天」都基于订单 `created_at` 真实聚合，种子订单时间按「今天往前推 N 天」生成。

### 阶段 4：设置 + 演示数据

| 方法 | 路径 | 权限 | 说明 |
|---|---|---|---|
| GET | `/api/admin/settings` | 管理员 | 店铺设置（单行表，首次访问自动落默认值） |
| PUT | `/api/admin/settings` | 管理员 | 保存设置（店名不能为空、运费/门槛非负） |
| GET | `/api/admin/demo/status` | 管理员 | 各表数据量（账号/会员/分类/商品/订单/券/购物车） |
| POST | `/api/admin/demo/reset` | 管理员 | 重置订单/购物车/优惠券（商品与账号保留） |

前端 `src/mock/` 已整体删除：格式化工具迁到 `src/utils/format.js`，所有页面数据均来自 `/api/*`。

### 安全设计

- 密码只存 BCrypt 哈希，`AccountVO` 不含密码字段
- 登录入口拆分：`/api/auth/admin/login` 与 `/api/auth/user/login` 各自强制角色
- 失败锁定：同一账号 10 分钟内失败 `mall.security.login.max-fails`（默认 5）次 → 锁定 `lock-minutes`（默认 10）分钟，返回 429；计数取自 `sys_login_log`
- 防账号枚举：账号不存在与密码错误统一提示「账号或密码不正确」
- 登录成功/失败都写 `sys_login_log`（含 IP），`POST /api/admin/demo/reset` 会清空它
- 上传图片通过 `/files/**` 提供，Vite dev 已代理该前缀；生产环境请由 Nginx/网关转发或改为 OSS
- 票据为 HS256 JWT（jjwt），12 小时过期
- `AuthInterceptor` 每个请求回表校验账号存在且状态为「正常」→ **停用账号后旧票据立即失效**
- `/api/admin/**` 在拦截器里统一要求 `role=admin`，业务代码不用重复判权限
- 删除护栏：不能删自己、不能删掉最后一个管理员；停用同理

## 怎么加一个新业务模块

以「商品」为例，照抄 account 模块的分层即可：

```
modules/product/
├─ controller/ShopProductController.java   @RestController("/api/shop")           买家侧
├─ controller/AdminProductController.java  @RestController("/api/admin/products")  管理侧
├─ service/ProductService.java + impl/
├─ entity/Product.java                     @TableName("sp_product")
├─ mapper/ProductMapper.java               extends BaseMapper<Product>
└─ dto/ProductVO.java、ProductCreateRequest.java
```

买家侧与后台侧的接口习惯分成两个 Controller（`AppXxxController` / `AdminXxxController`），权限交给拦截器按 URL 前缀判断，业务代码里不用写。

1. 在 `db/schema.sql` 里追加 `CREATE TABLE IF NOT EXISTS sp_product (...)`（自动建表，无需手工执行）
2. Mapper 加 `@Mapper` 并继承 `BaseMapper`（已被 `@MapperScan` 覆盖）
3. 分页用 `PageResult.of(page, ProductVO::of)`，和账号列表返回结构一致
4. 需要登录的方法什么都不用做（拦截器已覆盖 `/api/**`）；需要管理员就放到 `/api/admin/**` 下
5. 从后台建的账号天然可访问后台接口 —— 无需额外配置

## 本地联调

前端 `vite.config.js` 已把 `/api` 代理到 `http://127.0.0.1:8080`（可用 `API_TARGET` 覆盖）：

```bash
npm run dev            # 前端 5273
npm run server:java    # 后端 8080
```

后端也可直接用 `curl` 调：

```bash
curl -s http://127.0.0.1:8080/api/health
curl -s -X POST http://127.0.0.1:8080/api/auth/login \
  -H 'Content-Type: application/json' \
  -d '{"account":"admin@shiguang.com","password":"admin123","loginAs":"admin"}'
```

## 阶段进度

| 阶段 | 内容 | 状态 |
|---|---|---|
| 0 | 登录/账号（sys_account、JWT、拦截器） | ✅ 已完成 |
| 1 | 分类 + 商品（sp_category / sp_product / sp_product_image / sp_product_spec / sp_sku），含图片上传 | ✅ 完成（前后端 + 测试） |
| 2 | 订单 + 购物车 + 结算（事务扣库存、满减）+ 优惠券 | ✅ 完成（前后端 + 测试） |
| 3 | 会员 + 仪表盘聚合（sp_member、登录页经营数据） | ✅ 完成（前后端 + 测试） |
| 4 | 营销 + 设置 + 上传 + 删除 mock | ✅ 完成（src/mock 已删除） |
| 5 | 买家订单流转：我的订单 / 详情 / 付款 / 确认收货 / 取消 / 再来一单 | ✅ 完成（前后端 + 测试） |

## 测试

接口测试不需要浏览器，直接对着 8080 打（脚本内 `API_HOST` 可覆盖）：

```bash
node scripts/smoke-auth-api.mjs          # 登录 / 账号 38 项
node scripts/smoke-products-api.mjs      # 商品 / 分类 / 上传 59 项
node scripts/smoke-cart-order-api.mjs    # 购物车 / 下单 / 后台订单 33 项
node scripts/smoke-buyer-order-api.mjs   # 买家付款→发货→收货→取消→再来一单 36 项
node scripts/smoke-dashboard-api.mjs     # 仪表盘 / 会员 35 项
node scripts/smoke-settings-api.mjs      # 设置 / 演示数据 21 项
node scripts/smoke-persist.mjs           # MySQL 持久化 13 项
```

UI 测试（需要 `npm run dev` + 无头 Chrome 9222）见根 README。

脚本开跑前会调 `POST /api/admin/demo/reset` 把订单/购物车/券恢复成种子状态，互相之间不会串数据；账号相关脚本用带时间戳的临时账号并在结束时清理。
