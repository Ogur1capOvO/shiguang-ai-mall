"""演示分类 / 商品种子（含图集、规格、SKU 笛卡尔积）。

规格写法："颜色:雾黑,象牙白"、"版本:标准版,降噪 Pro+100"（+100 表示相对基础价加价）。
"""

import itertools
import logging
import re
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models.catalog import Category, Product, ProductImage, ProductSpec, Sku
from app.modules.product import assembler

logger = logging.getLogger("mall")

DELTA = re.compile(r"^(.*?)\+(\d+(?:\.\d+)?)$")

CATEGORIES = [
    ("新品首发", "新", "c1"),
    ("数码电子", "数", "c2"),
    ("潮流服饰", "服", "c3"),
    ("品质家居", "家", "c4"),
    ("美食生鲜", "食", "c5"),
    ("礼品精选", "礼", "c6"),
]

# sku, 名称, 副标题, 品牌, 分类, 售价, 市场价, 库存, 销量, 角标, 图片名, 是否下架, 规格
PRODUCTS = [
    (
        "DG-2026-001",
        "无线蓝牙耳机 · 雾黑",
        "主动降噪 · 蓝牙5.3 · 长续航30小时 · 高保真音质 · 触控操作",
        "拾光",
        "数码电子",
        299,
        399,
        1286,
        3420,
        "热卖",
        "headphone",
        False,
        ["颜色:雾黑,象牙白,珊瑚橙", "版本:标准版,降噪 Pro+100"],
    ),
    (
        "DG-2026-002",
        "智能运动手表",
        "GPS 双频定位 · 15 天续航 · 100+ 运动模式",
        "云感",
        "数码电子",
        899,
        1099,
        640,
        1880,
        "新品",
        "watch",
        False,
        ["颜色:星空黑,云雾灰"],
    ),
    (
        "FS-2026-018",
        "白色缓震跑鞋",
        "轻量回弹中底 · 透气网面 · 日常通勤",
        "拾光",
        "潮流服饰",
        459,
        569,
        420,
        1024,
        None,
        "shoes",
        False,
        ["尺码:39,40,41,42,43"],
    ),
    (
        "FS-2026-021",
        "针织羊毛围巾",
        "100% 美利奴羊毛 · 亲肤不扎",
        "拾光",
        "潮流服饰",
        159,
        199,
        85,
        1208,
        None,
        "scarf",
        False,
        ["颜色:米白,雾蓝,浅豆沙"],
    ),
    (
        "JJ-2026-007",
        "手冲咖啡器具套装",
        "滤杯 + 分享壶 + 手冲壶 · 入门友好",
        "未知",
        "品质家居",
        199,
        259,
        320,
        864,
        "特价",
        "coffee",
        False,
        ["规格:单人份,双人份"],
    ),
    (
        "JJ-2026-011",
        "莫兰迪保温杯",
        "316 不锈钢 · 12 小时保温",
        "拾光",
        "品质家居",
        129,
        169,
        0,
        1120,
        None,
        "bottle",
        False,
        ["颜色:雾蓝,奶白,豆沙"],
    ),
    (
        "DG-2026-009",
        "便携蓝牙音箱",
        "IPX7 防水 · 360° 环绕声",
        "声动",
        "数码电子",
        249,
        329,
        560,
        760,
        None,
        "speaker",
        False,
        ["颜色:橙色,岩灰"],
    ),
    (
        "SP-2026-015",
        "手工巧克力礼盒",
        "比利时黑巧 · 混合口味 · 送礼佳选",
        "未知",
        "美食生鲜",
        169,
        219,
        210,
        645,
        None,
        "chocolate",
        True,
        ["口味:混合装,纯黑巧,牛奶巧"],
    ),
    (
        "DG-2026-010",
        "真无线耳机 青春版",
        "轻巧入耳 · 双麦克风通话降噪",
        "拾光",
        "数码电子",
        199,
        249,
        860,
        1520,
        "特价",
        "headphone",
        False,
        ["颜色:雾黑,象牙白"],
    ),
    (
        "DG-2026-011",
        "降噪耳机 Lite",
        "混合主动降噪 · 通透模式",
        "声动",
        "数码电子",
        399,
        499,
        260,
        930,
        None,
        "headphone",
        False,
        ["颜色:雾黑,雾蓝"],
    ),
    (
        "FS-2026-030",
        "羊绒混纺大衣",
        "10% 羊绒 · 立体剪裁",
        "拾光",
        "潮流服饰",
        899,
        1099,
        60,
        320,
        "新品",
        "scarf",
        False,
        ["尺码:S,M,L"],
    ),
    (
        "FS-2026-031",
        "纯棉基础 T 恤",
        "260g 重磅纯棉 · 不变形",
        "未知",
        "潮流服饰",
        89,
        129,
        1200,
        2400,
        None,
        "shoes",
        False,
        ["尺码:S,M,L,XL"],
    ),
    (
        "JJ-2026-020",
        "香薰蜡烛礼盒",
        "大豆蜡 · 无烟少耗",
        "未知",
        "品质家居",
        269,
        329,
        180,
        410,
        None,
        "coffee",
        False,
        ["香型:雪松,白茶"],
    ),
    (
        "JJ-2026-021",
        "陶瓷马克杯",
        "哑光釉面 · 微波炉可用",
        "拾光",
        "品质家居",
        69,
        99,
        900,
        1800,
        None,
        "bottle",
        False,
        ["颜色:奶白,雾蓝"],
    ),
    (
        "SP-2026-030",
        "挂耳咖啡 24 包",
        "中度烘焙 · 独立锁鲜",
        "未知",
        "美食生鲜",
        99,
        139,
        520,
        2100,
        "热卖",
        "coffee",
        False,
        ["口味:拼配,单品"],
    ),
    (
        "SP-2026-031",
        "坚果礼盒 8 件装",
        "每日一小袋 · 混合坚果",
        "未知",
        "美食生鲜",
        199,
        259,
        40,
        520,
        None,
        "chocolate",
        False,
        ["规格:8 件装,12 件装"],
    ),
]


def seed(db: Session) -> None:
    """分类与商品分别判空，互不影响。"""
    if int(db.scalar(select(func.count()).select_from(Category)) or 0) == 0:
        _seed_categories(db)
        logger.info("[seed] 已种入 %s 个分类", len(CATEGORIES))

    if int(db.scalar(select(func.count()).select_from(Product)) or 0) > 0:
        logger.info("[seed] 商品表已有数据，跳过种子")
        return
    _seed_products(db)
    logger.info("[seed] 已种入 %s 件商品（含图集/规格/SKU）", len(PRODUCTS))


def _seed_categories(db: Session) -> None:
    for index, (name, icon_text, color) in enumerate(CATEGORIES, start=1):
        db.add(Category(name=name, icon_text=icon_text, color=color, sort_no=index, enabled=True))
    db.commit()


def _seed_products(db: Session) -> None:
    category_ids = {c.name: c.id for c in db.scalars(select(Category))}
    for (
        sku,
        name,
        subtitle,
        brand,
        category_name,
        price,
        market_price,
        stock,
        sales,
        tags,
        image,
        off_shelf,
        spec_defs,
    ) in PRODUCTS:
        product = Product(
            sku=sku,
            name=name,
            subtitle=subtitle,
            brand=brand,
            category_id=category_ids.get(category_name, 1),
            price=Decimal(price),
            market_price=Decimal(market_price),
            stock=stock,
            sales=sales,
            off_shelf=off_shelf,
            tags=tags,
            services="正品保障,7 天无理由退货",
            description=f"{name}，拾光市集甄选商品。",
        )
        db.add(product)
        db.flush()

        for index in range(4):
            db.add(ProductImage(product_id=product.id, url=f"/images/{image}.jpg", sort_no=index))

        names: list[str] = []
        values: list[list[str]] = []
        deltas: list[list[Decimal]] = []
        for sort_no, definition in enumerate(spec_defs):
            spec_name, _, raw_values = definition.partition(":")
            labels: list[str] = []
            offsets: list[Decimal] = []
            for raw in raw_values.split(","):
                value = raw.strip()
                delta = Decimal("0")
                matched = DELTA.match(value)
                if matched:
                    value = matched.group(1).strip()
                    delta = Decimal(matched.group(2))
                labels.append(value)
                offsets.append(delta)
            names.append(spec_name.strip())
            values.append(labels)
            deltas.append(offsets)
            db.add(
                ProductSpec(
                    product_id=product.id,
                    name=spec_name.strip(),
                    values_json=[
                        {"label": label, "delta": int(offset)}
                        for label, offset in zip(labels, offsets, strict=True)
                    ],
                    sort_no=sort_no,
                )
            )

        combos = list(itertools.product(*values)) if names else [()]
        base = stock // max(1, len(combos))
        remainder = stock % max(1, len(combos))
        for index, combo in enumerate(combos):
            spec = dict(zip(names, combo, strict=True))
            sku_price = Decimal(price)
            for position, spec_name in enumerate(names):
                if spec[spec_name] in values[position]:
                    sku_price += deltas[position][values[position].index(spec[spec_name])]
            db.add(
                Sku(
                    product_id=product.id,
                    spec_key=assembler.build_spec_key(spec),
                    price=sku_price,
                    stock=base + (remainder if index == 0 else 0),
                    enabled=True,
                )
            )
    db.commit()
