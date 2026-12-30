"""演示会员种子：补齐 12 个买家账号 + 会员档案（口令统一 123456）。"""

import logging

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.db.models.account import Account
from app.db.models.setting import Member

logger = logging.getLogger("mall")

# 手机号, 昵称, 等级, 成长值, 收藏, 足迹, 积分, 地址
MEMBERS = [
    ("13800004210", "林小满", "普通会员", 1280, 0, 6, 128, 3),
    ("13812344210", "陈嘉禾", "黄金会员", 8620, 0, 0, 620, 2),
    ("13912348823", "王雨桐", "黄金会员", 6400, 0, 0, 480, 1),
    ("13712346098", "李泽楷", "普通会员", 320, 0, 0, 32, 1),
    ("13612347754", "赵敏", "钻石会员", 16800, 0, 0, 1680, 4),
    ("13512342280", "孙悦", "普通会员", 120, 0, 0, 12, 1),
    ("13412341907", "周子豪", "白银会员", 2100, 0, 0, 210, 2),
    ("13312345541", "吴桐", "普通会员", 260, 0, 0, 26, 1),
    ("13212348816", "郑一帆", "白银会员", 1900, 0, 0, 190, 1),
    ("13112343322", "冯晓", "普通会员", 0, 0, 0, 0, 0),
    ("13012347788", "许清", "黄金会员", 7200, 0, 0, 720, 2),
    ("13912340099", "何冉", "普通会员", 480, 0, 0, 48, 1),
]

DISABLED_PHONE = "13312345541"


def seed(db: Session) -> None:
    """补齐买家账号与会员档案，已有账号只补档案。"""
    created = 0
    for phone, name, level, growth, collect, footprint, points, addresses in MEMBERS:
        account = db.scalar(select(Account).where(Account.account == phone).limit(1))
        if account is None:
            account = Account(
                account=phone,
                password=hash_password("123456"),
                name=name,
                role="user",
                phone=phone,
                status="已禁用" if phone == DISABLED_PHONE else "正常",
            )
            db.add(account)
            db.flush()
            created += 1
        if _member_exists(db, account.id):
            continue
        db.add(
            Member(
                account_id=account.id,
                level=level,
                growth=growth,
                collect=collect,
                footprint=footprint,
                points=points,
                addresses=addresses,
            )
        )
    db.commit()
    filled = _backfill(db)
    if created or filled:
        logger.info("[seed] 补齐 %s 个买家账号、%s 份会员档案", created, filled)


def _backfill(db: Session) -> int:
    """任何买家账号都应有会员档案（历史数据兜底）。"""
    filled = 0
    for account in db.scalars(select(Account).where(Account.role == "user")):
        if _member_exists(db, account.id):
            continue
        db.add(Member(account_id=account.id, level="普通会员"))
        filled += 1
    if filled:
        db.commit()
    return filled


def _member_exists(db: Session, account_id: int) -> bool:
    return bool(
        db.scalar(select(func.count()).select_from(Member).where(Member.account_id == account_id))
    )
