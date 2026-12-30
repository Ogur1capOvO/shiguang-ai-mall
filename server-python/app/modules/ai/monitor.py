"""AI 监控与本地检索评测。"""

from datetime import datetime, timedelta
from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.core import response
from app.core.config import settings
from app.core.deps import LoginAccount, require_admin, require_login
from app.core.errors import BizError
from app.db.models.ai import AiRun as Run
from app.db.session import get_db
from app.modules.ai import benchmark, guide, knowledge, metrics, quality

router = APIRouter(tags=["AI 运营监控"])


class Rating(BaseModel):
    score: Literal[-1, 0, 1]


@router.put("/api/app/ai/feedback/{key}")
def rate(
    key: str,
    body: Rating,
    login: LoginAccount = Depends(require_login),
    db: Session = Depends(get_db),
):
    row = db.scalar(
        select(Run).where(
            Run.id == key,
            Run.account_id == login.id,
            Run.channel.not_in(["admin", "evaluation"]),
            Run.outcome.not_in(["error", "cancelled"]),
        )
    )
    if not row:
        raise BizError("找不到该回答", 404)
    row.feedback = body.score or None
    db.flush()
    return response.ok({"score": row.feedback or 0})


def count(condition):
    return func.sum(case((condition, 1), else_=0))


@router.get("/api/admin/ai/overview", dependencies=[Depends(require_admin)])
def overview(
    days: Literal["1", "7", "30"] = "7",
    channel: Literal["all", "buyer", "admin", "guide", "stream", "evaluation"] = "all",
    db: Session = Depends(get_db),
):
    start = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(
        days=int(days) - 1
    )
    filters = [Run.created_at >= start]
    if channel != "all":
        filters.append(Run.channel == channel)
    day = func.date(Run.created_at)
    stats = db.execute(
        select(
            day.label("day"),
            func.count().label("requests"),
            count(Run.channel.in_(["guide", "stream"])).label("guideRequests"),
            count(Run.outcome == "cached").label("cached"),
            count(Run.outcome == "error").label("errors"),
            count(Run.outcome == "fallback").label("fallbacks"),
            count((Run.outcome == "no_match") & (Run.channel != "evaluation")).label("noMatch"),
            count(Run.outcome == "cancelled").label("cancelled"),
            func.sum(Run.elapsed).label("elapsed"),
            func.sum(Run.calls).label("calls"),
            func.sum(Run.reported).label("reported"),
            func.sum(Run.input_tokens).label("input"),
            func.sum(Run.output_tokens).label("output"),
            func.sum(Run.tools).label("tools"),
            func.sum(Run.tool_errors).label("toolErrors"),
            func.sum(Run.cost).label("cost"),
            func.count(Run.cost).label("priced"),
            count(Run.feedback == 1).label("positive"),
            count(Run.feedback == -1).label("negative"),
            func.count(Run.first_ms).label("previews"),
            func.sum(Run.first_ms).label("firstMs"),
            count(Run.hits > 0).label("retrieved"),
            count(Run.route != "").label("searches"),
        )
        .where(*filters)
        .group_by(day)
        .order_by(day)
    ).mappings()
    daily = [
        {"day": str(r["day"]), **{k: float(v or 0) for k, v in r.items() if k != "day"}}
        for r in stats
    ]
    recent = db.scalars(select(Run).where(*filters).order_by(Run.created_at.desc()).limit(30))
    rows = [
        {
            "id": r.id,
            "time": r.created_at.isoformat(),
            "channel": r.channel,
            "model": r.model,
            "status": r.outcome,
            "elapsed": r.elapsed,
            "input": r.input_tokens,
            "output": r.output_tokens,
            "calls": r.calls,
            "reported": r.reported,
            "cost": r.cost,
            "steps": r.steps,
            "route": r.route,
            "hits": r.hits,
            "firstMs": r.first_ms,
            "feedback": r.feedback,
        }
        for r in recent
    ]
    return response.ok(
        {
            "daily": daily,
            "recent": rows,
            "langfuse": metrics.configured(),
            "quality": {"active": settings.guide_prompt_version, "count": len(quality.CASES)},
        }
    )


@router.post("/api/admin/ai/evaluate", dependencies=[Depends(require_admin)])
def evaluate(db: Session = Depends(get_db)):
    docs = knowledge.corpus(db)
    results = []
    for question, expected in benchmark.HOLDOUT.items():
        matches, route = guide.search(question, docs)
        ids = [d["id"] for d in matches]
        results.append(
            {
                "question": question,
                "expected": expected,
                "route": route,
                "titles": [d["title"] for d in matches],
                "rank": ids.index(expected) + 1 if expected in ids else 0,
            }
        )
    return response.ok(results)
