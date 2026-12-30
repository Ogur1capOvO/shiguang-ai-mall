"""演示账号种子（含超级管理员 super@shiguang.com / super123）。"""

import logging

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.roles import ROLE_ADMIN, ROLE_SUPER
from app.core.security import hash_password
from app.db.models.account import Account

logger = logging.getLogger("mall")

ACCOUNTS = [
    ("super@shiguang.com", "super123", "超级管理员", ROLE_SUPER, "13800000001"),
    ("admin@shiguang.com", "admin123", "林掌柜", ROLE_ADMIN, "13800000000"),
    ("13800004210", "123456", "林小满", "user", "13800004210"),
]


def seed(db: Session) -> None:
    """账号表为空时写入演示账号；非空时只补超管，避免覆盖手工改过的密码。"""
    total = int(db.scalar(select(func.count()).select_from(Account)) or 0)
    if total > 0:
        logger.info("[seed] 账号表已有 %s 条数据，跳过种子", total)
        _ensure_super_admin(db)
        return
    for account, raw_password, name, role, phone in ACCOUNTS:
        db.add(
            Account(
                account=account,
                password=hash_password(raw_password),
                name=name,
                role=role,
                phone=phone,
                status="正常",
            )
        )
    db.commit()
    logger.info("[seed] 已种入演示账号：super@shiguang.com / admin@shiguang.com / 13800004210")


def _ensure_super_admin(db: Session) -> None:
    """老库没有超管时，把 id 最小的管理员提升为超管（幂等，可重复执行）。"""
    exists = db.scalar(select(func.count()).select_from(Account).where(Account.role == ROLE_SUPER))
    if int(exists or 0) > 0:
        return
    target = db.scalar(
        select(Account).where(Account.role == ROLE_ADMIN).order_by(Account.id.asc()).limit(1)
    )
    if target is None:
        logger.warning("[seed] 未找到可提升为超级管理员的账号，请手工创建")
        return
    target.role = ROLE_SUPER
    db.commit()
    logger.warning("[seed] 历史库无超级管理员，已将账号 %s 提升为超级管理员", target.account)
