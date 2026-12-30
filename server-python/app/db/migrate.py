"""建库与迁移：启动时自动建库并执行 alembic upgrade head。"""

import logging
import re
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text

from app.core.config import settings

logger = logging.getLogger("mall")

ROOT = Path(__file__).resolve().parents[2]


def ensure_database() -> None:
    """数据库不存在时创建，等价于原 JDBC 的 createDatabaseIfNotExist。"""
    if not re.fullmatch(r"[A-Za-z0-9_]+", settings.mysql_db):
        raise RuntimeError("MYSQL_DB 只能包含字母、数字与下划线")
    engine = create_engine(settings.database_url(with_db=False), isolation_level="AUTOCOMMIT")
    try:
        with engine.connect() as connection:
            connection.execute(
                text(
                    f"CREATE DATABASE IF NOT EXISTS `{settings.mysql_db}` "
                    "DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
                )
            )
    finally:
        engine.dispose()


def upgrade_to_head() -> None:
    """执行迁移到最新版本；表已存在时 Alembic 会按版本号跳过。"""
    ensure_database()
    config = Config(str(ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(ROOT / "migrations"))
    # 应用已配置 JSON 日志，迁移时不要被 alembic.ini 的日志配置覆盖
    config.attributes["skip_logging"] = True
    command.upgrade(config, "head")
    logger.info("[migrate] 数据库结构已是最新版本")
