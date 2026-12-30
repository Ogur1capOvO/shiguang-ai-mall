"""AI 助手接口：买家只读问答、管理员问答与写操作二次确认。"""

import json
from typing import Literal

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.core import cache, response
from app.core.config import settings
from app.core.deps import LoginAccount, require_admin, require_login
from app.core.errors import BizError
from app.db.session import get_db
from app.modules.ai import actions, bots, guardrails, guide, knowledge, memory, metrics, quality
from app.modules.ai.schemas import (
    ActionConfirmRequest,
    BuyerChatRequest,
    ChatRequest,
    PreferenceRequest,
)

app_router = APIRouter(prefix="/api/app/ai", tags=["AI 助手"])
admin_router = APIRouter(prefix="/api/admin/ai", tags=["AI 助手"])


@app_router.post("/chat")
def buyer_chat(
    request: BuyerChatRequest,
    login: LoginAccount = Depends(require_login),
    db: Session = Depends(get_db),
):
    """买家问答：工具只读且只作用于本人数据。"""
    _guard(login, request.message)
    return response.ok(
        metrics.measured(login, "buyer", lambda: memory.respond(db, login.id, request))
    )


@admin_router.post("/chat")
def admin_chat(
    request: ChatRequest,
    login: LoginAccount = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """管理员问答：写操作只生成待确认草案。"""
    _guard(login, request.message)
    return response.ok(
        metrics.measured(login, "admin", lambda: bots.admin_answer(db, login.id, request.message))
    )


@admin_router.post("/quality")
def quality_check(
    version: Literal["v1", "v2"],
    case: int = Query(ge=0, lt=len(quality.CASES)),
    login: LoginAccount = Depends(require_admin),
):
    _guard(login)
    return response.ok(
        metrics.measured(login, "evaluation", lambda: quality.evaluate(case, version))
    )


@admin_router.post("/actions/{token}")
def confirm_action(
    token: str,
    request: ActionConfirmRequest,
    login: LoginAccount = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """确认或取消草案；确认后才真正写库，且仅发起人可操作。"""
    data = actions.confirm(db, token, login.id, request.approve)
    message = "操作已执行" if data["status"] == "confirmed" else "操作已取消"
    return response.ok(data, message)


def _guard(login: LoginAccount, message: str = "") -> None:
    """按账号限流，避免 AI 调用拖垮后端或消耗额度。"""
    if not cache.allow("ai", f"account:{login.id}", settings.ai_limit_per_minute):
        raise BizError("AI 助手调用过于频繁，请稍后再试", 429)
    guardrails.check(message)


@app_router.post("/guide")
def buyer_guide(
    request: ChatRequest,
    login: LoginAccount = Depends(require_login),
    docs: list = Depends(knowledge.corpus),
):
    """购物指南仅检索公开文档，不绑定订单或写操作工具。"""
    _guard(login, request.message)
    return response.ok(
        metrics.measured(login, "guide", lambda: guide.answer(request.message, docs))
    )


@app_router.post(
    "/guide/stream",
    response_class=StreamingResponse,
    responses={200: {"content": {"text/event-stream": {}}}},
)
def stream_guide(
    request: ChatRequest,
    login: LoginAccount = Depends(require_login),
    docs: list = Depends(knowledge.corpus),
):
    """POST SSE。preview 是临时内容，客户端仅保留 done 中的最终结果。"""
    _guard(login, request.message)

    def generate():
        for name, data in metrics.stream(login, guide.events(request.message, corpus=docs)):
            yield f"event: {name}\ndata: {json.dumps(data,ensure_ascii=False)}\n\n"

    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache, no-transform", "X-Accel-Buffering": "no"},
    )


@app_router.get("/conversations")
def conversations(
    keyword: str = Query("", max_length=80),
    page: int = Query(1, ge=1),
    login: LoginAccount = Depends(require_login),
    db: Session = Depends(get_db),
):
    return response.ok(memory.listing(db, login.id, keyword, page))


@app_router.get("/conversations/{key}")
def conversation(
    key: str, login: LoginAccount = Depends(require_login), db: Session = Depends(get_db)
):
    row = memory.find(db, login.id, key)
    return response.ok({**memory.info(row), "turns": row.turns})


@app_router.delete("/conversations/{key}")
def remove_conversation(
    key: str, login: LoginAccount = Depends(require_login), db: Session = Depends(get_db)
):
    memory.remove(db, login.id, key)
    return response.ok({"deleted": True})


@app_router.get("/preference")
def preference(login: LoginAccount = Depends(require_login), db: Session = Depends(get_db)):
    return response.ok({"content": memory.preference(db, login.id)})


@app_router.put("/preference")
def save_preference(
    request: PreferenceRequest,
    login: LoginAccount = Depends(require_login),
    db: Session = Depends(get_db),
):
    guardrails.check(request.content)
    return response.ok(memory.save_preference(db, login.id, request.content))
