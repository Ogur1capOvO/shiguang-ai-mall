"""AI 待确认动作：管理端写操作先落草案，人工确认后才真正执行。"""

from datetime import datetime
from typing import Any

from sqlalchemy import JSON, BigInteger, DateTime, ForeignKey, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base

PENDING = "pending"
CONFIRMED = "confirmed"
CANCELLED = "cancelled"
FAILED = "failed"
EXPIRED = "expired"


class AiAction(Base):
    """sys_ai_action：一次性、绑定发起人、带过期时间的写操作草案。"""

    __tablename__ = "sys_ai_action"
    __table_args__ = (Index("idx_ai_action_account", "account_id", "status", "created_at"),)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    token: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    account_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    tool: Mapped[str] = mapped_column(String(64), nullable=False)
    args_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    summary: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default=PENDING)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.now)
    expires_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    executed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    result_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)


class Conversation(Base):
    __tablename__ = "sys_ai_conversation"
    __table_args__ = (Index("idx_ai_owner_time", "account_id", "updated_at"),)

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    account_id: Mapped[int] = mapped_column(ForeignKey("sys_account.id", ondelete="CASCADE"))
    title: Mapped[str] = mapped_column(String(48))
    turns: Mapped[list[dict[str, Any]]] = mapped_column(JSON)
    version: Mapped[int]
    updated_at: Mapped[datetime] = mapped_column(DateTime)


class Preference(Base):
    __tablename__ = "sys_ai_preference"
    account_id: Mapped[int] = mapped_column(
        ForeignKey("sys_account.id", ondelete="CASCADE"), primary_key=True
    )
    content: Mapped[str] = mapped_column(String(240))


class KnowledgeDocument(Base):
    __tablename__ = "sys_ai_document"
    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    title: Mapped[str] = mapped_column(String(80))
    category: Mapped[str] = mapped_column(String(32))
    content: Mapped[str] = mapped_column(Text)
    chunks: Mapped[list[str]] = mapped_column(JSON)
    published: Mapped[bool] = mapped_column(default=False, index=True)
    version: Mapped[int] = mapped_column(default=1)
    updated_at: Mapped[datetime] = mapped_column(DateTime)
    __mapper_args__ = {"version_id_col": version}


class AiRun(Base):
    __tablename__ = "sys_ai_run"
    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, index=True)
    account_id: Mapped[int] = mapped_column(BigInteger)
    channel: Mapped[str] = mapped_column(String(16))
    outcome: Mapped[str] = mapped_column(String(20))
    model: Mapped[str] = mapped_column(String(128))
    elapsed: Mapped[int]
    first_ms: Mapped[int | None]
    calls: Mapped[int]
    reported: Mapped[int]
    input_tokens: Mapped[int]
    output_tokens: Mapped[int]
    cost: Mapped[float | None]
    tools: Mapped[int]
    tool_errors: Mapped[int]
    route: Mapped[str] = mapped_column(String(16))
    hits: Mapped[int]
    feedback: Mapped[int | None]
    steps: Mapped[list[dict[str, Any]]] = mapped_column(JSON)
