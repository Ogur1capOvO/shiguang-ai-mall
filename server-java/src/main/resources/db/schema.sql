-- ============================================================
--  拾光市集 · 登录/账号 表结构（MySQL 8.0）
--  启动时由 spring.sql.init 自动执行；全部 IF NOT EXISTS，可重复跑
-- ============================================================

CREATE TABLE IF NOT EXISTS `sys_account`
(
    `id`         BIGINT       NOT NULL AUTO_INCREMENT COMMENT '主键',
    `account`    VARCHAR(64)  NOT NULL COMMENT '登录账号：邮箱或 11 位手机号',
    `password`   VARCHAR(100) NOT NULL COMMENT 'BCrypt 哈希',
    `name`       VARCHAR(64)  NOT NULL COMMENT '显示名称',
    `role`       VARCHAR(16)  NOT NULL DEFAULT 'user' COMMENT '角色：admin / user',
    `phone`      VARCHAR(20)           DEFAULT NULL COMMENT '手机号',
    `status`     VARCHAR(16)  NOT NULL DEFAULT '正常' COMMENT '状态：正常 / 已禁用',
    `created_at` DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    `updated_at` DATETIME              DEFAULT NULL COMMENT '更新时间',
    PRIMARY KEY (`id`),
    UNIQUE KEY `uk_account` (`account`),
    KEY `idx_role` (`role`),
    KEY `idx_status` (`status`)
) ENGINE = InnoDB
  DEFAULT CHARSET = utf8mb4
  COLLATE = utf8mb4_general_ci COMMENT ='登录账号';

CREATE TABLE IF NOT EXISTS `sys_login_log`
(
    `id`         BIGINT      NOT NULL AUTO_INCREMENT COMMENT '主键',
    `account`    VARCHAR(64) NOT NULL COMMENT '登录账号',
    `ok`         TINYINT     NOT NULL DEFAULT 0 COMMENT '是否成功：1/0',
    `message`    VARCHAR(200)         DEFAULT NULL COMMENT '结果说明',
    `ip`         VARCHAR(64)          DEFAULT NULL COMMENT '来源 IP',
    `created_at` DATETIME    NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '时间',
    PRIMARY KEY (`id`),
    KEY `idx_account` (`account`),
    KEY `idx_created_at` (`created_at`)
) ENGINE = InnoDB
  DEFAULT CHARSET = utf8mb4
  COLLATE = utf8mb4_general_ci COMMENT ='登录日志';

-- ============================================================
--  阶段 1：分类 + 商品（规格/图集规范化）
-- ============================================================

CREATE TABLE IF NOT EXISTS `sp_category`
(
    `id`         BIGINT      NOT NULL AUTO_INCREMENT COMMENT '主键',
    `name`       VARCHAR(64) NOT NULL COMMENT '分类名',
    `icon_text`  VARCHAR(8)           DEFAULT NULL COMMENT '图标文字（1 个字）',
    `color`      VARCHAR(16)          DEFAULT NULL COMMENT '色板 c1~c6',
    `sort_no`    INT         NOT NULL DEFAULT 0 COMMENT '排序，越小越前',
    `enabled`    TINYINT(1)  NOT NULL DEFAULT 1 COMMENT '是否启用',
    `created_at` DATETIME    NOT NULL DEFAULT CURRENT_TIMESTAMP,
    `updated_at` DATETIME             DEFAULT NULL,
    PRIMARY KEY (`id`),
    UNIQUE KEY `uk_category_name` (`name`),
    KEY `idx_sort` (`sort_no`)
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4 COLLATE = utf8mb4_general_ci COMMENT ='商品分类';

CREATE TABLE IF NOT EXISTS `sp_product`
(
    `id`           BIGINT         NOT NULL AUTO_INCREMENT COMMENT '主键',
    `sku`          VARCHAR(64)    NOT NULL COMMENT '商品级 SKU 编码',
    `name`         VARCHAR(128)   NOT NULL COMMENT '商品名',
    `subtitle`     VARCHAR(255)            DEFAULT NULL COMMENT '副标题/卖点',
    `brand`        VARCHAR(64)             DEFAULT NULL COMMENT '品牌',
    `category_id`  BIGINT         NOT NULL COMMENT '分类 id',
    `price`        DECIMAL(10, 2) NOT NULL DEFAULT 0.00 COMMENT '售价',
    `market_price` DECIMAL(10, 2) NOT NULL DEFAULT 0.00 COMMENT '市场价',
    `stock`        INT            NOT NULL DEFAULT 0 COMMENT '总库存（由 SKU 汇总）',
    `sales`        INT            NOT NULL DEFAULT 0 COMMENT '销量',
    `off_shelf`    TINYINT(1)     NOT NULL DEFAULT 0 COMMENT '是否下架',
    `tags`         VARCHAR(128)            DEFAULT NULL COMMENT '角标：热卖/新品/特价，逗号分隔',
    `services`     VARCHAR(255)            DEFAULT NULL COMMENT '服务承诺，逗号分隔',
    `description`  TEXT COMMENT '商品描述',
    `created_at`   DATETIME       NOT NULL DEFAULT CURRENT_TIMESTAMP,
    `updated_at`   DATETIME                DEFAULT NULL,
    PRIMARY KEY (`id`),
    UNIQUE KEY `uk_product_sku` (`sku`),
    KEY `idx_category` (`category_id`),
    KEY `idx_price` (`price`),
    KEY `idx_sales` (`sales`),
    KEY `idx_off_shelf` (`off_shelf`)
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4 COLLATE = utf8mb4_general_ci COMMENT ='商品';

CREATE TABLE IF NOT EXISTS `sp_product_image`
(
    `id`         BIGINT       NOT NULL AUTO_INCREMENT,
    `product_id` BIGINT       NOT NULL,
    `url`        VARCHAR(255) NOT NULL COMMENT '图片地址',
    `sort_no`    INT          NOT NULL DEFAULT 0,
    PRIMARY KEY (`id`),
    KEY `idx_product` (`product_id`)
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4 COLLATE = utf8mb4_general_ci COMMENT ='商品图集';

CREATE TABLE IF NOT EXISTS `sp_product_spec`
(
    `id`          BIGINT      NOT NULL AUTO_INCREMENT,
    `product_id`  BIGINT      NOT NULL,
    `name`        VARCHAR(32) NOT NULL COMMENT '规格名：颜色 / 版本',
    `values_json` JSON        NOT NULL COMMENT '可选值：[{"label":"雾黑","delta":0}]',
    `sort_no`     INT         NOT NULL DEFAULT 0,
    PRIMARY KEY (`id`),
    KEY `idx_product` (`product_id`)
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4 COLLATE = utf8mb4_general_ci COMMENT ='商品规格属性';

CREATE TABLE IF NOT EXISTS `sp_sku`
(
    `id`         BIGINT         NOT NULL AUTO_INCREMENT,
    `product_id` BIGINT         NOT NULL,
    `spec_key`   VARCHAR(255)   NOT NULL COMMENT '规格组合键，如 颜色=雾黑;版本=标准版',
    `price`      DECIMAL(10, 2) NOT NULL COMMENT '该组合售价',
    `stock`      INT            NOT NULL DEFAULT 0 COMMENT '该组合库存',
    `enabled`    TINYINT(1)     NOT NULL DEFAULT 1,
    PRIMARY KEY (`id`),
    UNIQUE KEY `uk_product_spec_key` (`product_id`, `spec_key`),
    KEY `idx_product` (`product_id`)
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4 COLLATE = utf8mb4_general_ci COMMENT ='商品 SKU';

-- ============================================================
--  阶段 2：购物车 / 订单 / 优惠券
-- ============================================================

CREATE TABLE IF NOT EXISTS `sp_cart_item`
(
    `id`         BIGINT   NOT NULL AUTO_INCREMENT,
    `account_id` BIGINT   NOT NULL COMMENT '买家账号 id',
    `product_id` BIGINT   NOT NULL,
    `sku_id`     BIGINT   NOT NULL,
    `spec_key`   VARCHAR(255) NOT NULL COMMENT '规格组合，便于展示',
    `qty`        INT      NOT NULL DEFAULT 1,
    `checked`    TINYINT(1) NOT NULL DEFAULT 1,
    `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    `updated_at` DATETIME          DEFAULT NULL,
    PRIMARY KEY (`id`),
    UNIQUE KEY `uk_cart_account_sku` (`account_id`, `sku_id`),
    KEY `idx_account` (`account_id`)
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4 COLLATE = utf8mb4_general_ci COMMENT ='购物车';

CREATE TABLE IF NOT EXISTS `sp_order`
(
    `id`            BIGINT         NOT NULL AUTO_INCREMENT,
    `order_no`      VARCHAR(32)    NOT NULL COMMENT '订单号 #SGxxxx',
    `account_id`    BIGINT         NOT NULL COMMENT '买家账号 id',
    `status`        VARCHAR(16)    NOT NULL DEFAULT '待付款' COMMENT '待付款/待发货/已发货/已完成/已取消',
    `items_amount`  DECIMAL(10, 2) NOT NULL DEFAULT 0.00 COMMENT '商品合计',
    `discount`      DECIMAL(10, 2) NOT NULL DEFAULT 0.00 COMMENT '优惠金额',
    `amount`        DECIMAL(10, 2) NOT NULL DEFAULT 0.00 COMMENT '实付金额',
    `coupon_id`     BIGINT                  DEFAULT NULL,
    `receiver_name` VARCHAR(64)             DEFAULT NULL,
    `receiver_phone` VARCHAR(20)            DEFAULT NULL,
    `address`       VARCHAR(255)            DEFAULT NULL,
    `remark`        VARCHAR(255)            DEFAULT NULL,
    `created_at`    DATETIME       NOT NULL DEFAULT CURRENT_TIMESTAMP,
    `paid_at`       DATETIME                DEFAULT NULL,
    `shipped_at`    DATETIME                DEFAULT NULL,
    `finished_at`   DATETIME                DEFAULT NULL,
    `canceled_at`   DATETIME                DEFAULT NULL,
    PRIMARY KEY (`id`),
    UNIQUE KEY `uk_order_no` (`order_no`),
    KEY `idx_account` (`account_id`),
    KEY `idx_status` (`status`),
    KEY `idx_created` (`created_at`)
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4 COLLATE = utf8mb4_general_ci COMMENT ='订单';

CREATE TABLE IF NOT EXISTS `sp_order_item`
(
    `id`           BIGINT         NOT NULL AUTO_INCREMENT,
    `order_id`     BIGINT         NOT NULL,
    `product_id`   BIGINT         NOT NULL,
    `sku_id`       BIGINT                  DEFAULT NULL,
    `name`         VARCHAR(128)   NOT NULL COMMENT '下单时商品名快照',
    `spec`         VARCHAR(255)            DEFAULT NULL COMMENT '规格快照',
    `cover`        VARCHAR(255)            DEFAULT NULL,
    `price`        DECIMAL(10, 2) NOT NULL COMMENT '成交单价',
    `market_price` DECIMAL(10, 2)          DEFAULT NULL,
    `qty`          INT            NOT NULL DEFAULT 1,
    PRIMARY KEY (`id`),
    KEY `idx_order` (`order_id`),
    KEY `idx_product` (`product_id`)
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4 COLLATE = utf8mb4_general_ci COMMENT ='订单明细';

CREATE TABLE IF NOT EXISTS `sp_coupon`
(
    `id`         BIGINT         NOT NULL AUTO_INCREMENT,
    `label`      VARCHAR(64)    NOT NULL COMMENT '券名：满 300 减 50',
    `threshold`  DECIMAL(10, 2) NOT NULL DEFAULT 0.00 COMMENT '门槛',
    `minus`      DECIMAL(10, 2) NOT NULL DEFAULT 0.00 COMMENT '优惠金额',
    `status`     VARCHAR(16)    NOT NULL DEFAULT '进行中' COMMENT '进行中/已停用',
    `start_at`   DATE                    DEFAULT NULL,
    `end_at`     DATE                    DEFAULT NULL,
    `claimed`    INT            NOT NULL DEFAULT 0 COMMENT '已领取',
    `used`       INT            NOT NULL DEFAULT 0 COMMENT '已核销',
    `created_at` DATETIME       NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (`id`),
    KEY `idx_status` (`status`)
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4 COLLATE = utf8mb4_general_ci COMMENT ='优惠券';

-- ============================================================
--  阶段 3：会员档案（挂 sys_account）
-- ============================================================

CREATE TABLE IF NOT EXISTS `sp_member`
(
    `id`          BIGINT      NOT NULL AUTO_INCREMENT,
    `account_id`  BIGINT      NOT NULL COMMENT '关联 sys_account.id',
    `level`       VARCHAR(16) NOT NULL DEFAULT '普通会员' COMMENT '普通/白银/黄金/钻石',
    `growth`      INT         NOT NULL DEFAULT 0 COMMENT '成长值',
    `collect`     INT         NOT NULL DEFAULT 0 COMMENT '收藏数',
    `footprint`   INT         NOT NULL DEFAULT 0 COMMENT '足迹数',
    `points`      INT         NOT NULL DEFAULT 0 COMMENT '积分',
    `addresses`   INT         NOT NULL DEFAULT 0 COMMENT '地址数',
    `created_at`  DATETIME    NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (`id`),
    UNIQUE KEY `uk_member_account` (`account_id`)
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4 COLLATE = utf8mb4_general_ci COMMENT ='会员档案';

-- ============================================================
--  阶段 4：店铺设置（单行表，id 固定为 1）
-- ============================================================

CREATE TABLE IF NOT EXISTS `sp_shop_setting`
(
    `id`                  BIGINT      NOT NULL,
    `name`                VARCHAR(64) NOT NULL DEFAULT '拾光市集',
    `slogan`              VARCHAR(128)         DEFAULT NULL,
    `service_phone`       VARCHAR(32)          DEFAULT NULL,
    `work_time`           VARCHAR(64)          DEFAULT NULL,
    `free_ship_threshold` DECIMAL(10, 2) NOT NULL DEFAULT 99.00,
    `shipping_fee`        DECIMAL(10, 2) NOT NULL DEFAULT 8.00,
    `no_reason_days`      INT         NOT NULL DEFAULT 7,
    `auto_confirm_days`   INT         NOT NULL DEFAULT 10,
    `stock_warn`          INT         NOT NULL DEFAULT 100,
    `allow_guest_cart`    TINYINT(1)  NOT NULL DEFAULT 1,
    `invoice`             TINYINT(1)  NOT NULL DEFAULT 1,
    `remark`              VARCHAR(255)         DEFAULT NULL,
    `updated_at`          DATETIME             DEFAULT NULL,
    PRIMARY KEY (`id`)
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4 COLLATE = utf8mb4_general_ci COMMENT ='店铺设置';
