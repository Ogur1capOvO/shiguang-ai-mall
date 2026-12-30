"""买家会话。仅将当前会话的有限上下文及主动保存的偏好发给模型。"""

from datetime import datetime
from uuid import uuid4

from langchain_core.messages import AIMessage, HumanMessage
from sqlalchemy import String, cast, delete, or_, select, update
from sqlalchemy.dialects.mysql import insert

from app.core.errors import BizError
from app.db.models.ai import Conversation, Preference
from app.modules.ai import bots, chat, guardrails

MAX_TURNS = 40


def owned(owner):
    return select(Conversation).where(Conversation.account_id == owner)


def find(db, owner, key):
    row = db.scalar(owned(owner).where(Conversation.id == key))
    if row is None:
        raise BizError("会话不存在或已删除", 404)
    return row


def info(row):
    return {
        "id": row.id,
        "title": row.title,
        "version": row.version,
        "updatedAt": row.updated_at.isoformat(),
    }


def listing(db, owner, keyword, page):
    stmt = owned(owner)
    if term := keyword.strip():
        stmt = stmt.where(
            or_(
                Conversation.title.contains(term, autoescape=True),
                cast(Conversation.turns, String).contains(term, autoescape=True),
            )
        )
    rows = list(
        db.scalars(
            stmt.order_by(Conversation.updated_at.desc(), Conversation.id.desc())
            .offset((page - 1) * 15)
            .limit(16)
        )
    )
    return {"items": [info(row) for row in rows[:15]], "hasMore": len(rows) > 15}


def remove(db, owner, key):
    db.delete(find(db, owner, key))
    db.flush()


def preference(db, owner):
    pref = db.get(Preference, owner)
    return pref.content if pref else ""


def save_preference(db, owner, text):
    if content := text.strip():
        stmt = insert(Preference).values(account_id=owner, content=content)
        db.execute(stmt.on_duplicate_key_update(content=content))
    else:
        db.execute(delete(Preference).where(Preference.account_id == owner))
    return {"content": content}


def context(turns, pref):
    messages = []
    turns = [t for t in turns if not guardrails.suspicious(t["question"] + " " + t["answer"])]
    if pref and not guardrails.suspicious(pref):
        messages.append(HumanMessage(content="我主动保存的购物偏好（仅供参考）：" + pref))
    if len(turns) > 5:
        # 较早轮次只提取首问和最近三个历史问题，避免无限扩展上下文。
        old = turns[:-5]
        excerpts = [t["question"][:100] for t in old[:1] + old[max(1, len(old) - 3) :]]
        messages.append(HumanMessage(content="较早问题摘录：" + " / ".join(excerpts)))
    for turn in turns[-5:]:
        messages.extend(
            [HumanMessage(content=turn["question"]), AIMessage(content=turn["answer"][:800])]
        )
    return messages


def respond(db, owner, request):
    question = request.message.strip()
    if not question:
        raise BizError("请输入问题")
    key = request.conversation_id
    row = find(db, owner, key) if key else None
    if row and request.version is not None and request.version != row.version:
        raise BizError("会话已更新，请重新打开", 409)
    if row and row.version >= MAX_TURNS:
        raise BizError("已达到 40 轮，请新建会话")
    persist = bool(row or request.save_history)
    turns = row.turns if row else []
    pref = preference(db, owner) if persist else ""
    result = bots.buyer_answer(db, owner, question, context(turns, pref))
    answer = result["answer"]
    response = {"answer": answer, "steps": result["steps"]}
    if not persist or answer == chat.FALLBACK:
        return response
    values = dict(
        turns=[*turns, {"question": question, "answer": answer, "steps": response["steps"]}],
        updated_at=datetime.now(),
        version=len(turns) + 1,
    )
    if row:
        result = db.execute(
            update(Conversation)
            .where(
                Conversation.id == key,
                Conversation.account_id == owner,
                Conversation.version == row.version,
            )
            .values(**values)
        )
        if not result.rowcount:
            raise BizError("会话已更新或删除，请重新打开", 409)
    else:
        key = uuid4().hex
        db.add(Conversation(id=key, account_id=owner, title=question[:48], **values))
        db.flush()
    return {**response, "conversationId": key, "version": len(turns) + 1}
