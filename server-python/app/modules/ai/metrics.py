"""按请求采集白名单指标。只向显式配置的 Langfuse 实例发送运行元数据。"""

import logging
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import datetime
from functools import lru_cache
from time import perf_counter
from uuid import uuid4

from app.core.config import settings
from app.db.models.ai import AiRun
from app.db.session import SessionLocal

logger = logging.getLogger("mall.ai.metrics")
current = ContextVar("ai_meter", default=None)


def configured():
    return bool(
        settings.langfuse_enabled
        and settings.langfuse_public_key
        and settings.langfuse_secret_key
        and settings.langfuse_base_url.strip()
    )


@lru_cache(maxsize=1)
def client():
    from langfuse import Langfuse
    from opentelemetry.sdk.trace import TracerProvider

    return Langfuse(
        public_key=settings.langfuse_public_key,
        secret_key=settings.langfuse_secret_key,
        base_url=settings.langfuse_base_url,
        tracer_provider=TracerProvider(),
        timeout=3,
    )


def persist(row):
    with SessionLocal.begin() as db:
        db.add(row)


class Meter:
    def __init__(self, login, channel):
        self.start = perf_counter()
        self.row = AiRun(
            id=uuid4().hex,
            account_id=login.id,
            channel=channel,
            created_at=datetime.now(),
            outcome="error",
            model=settings.deepseek_model[:128],
            input_tokens=0,
            output_tokens=0,
            reported=0,
            calls=0,
            tools=0,
            tool_errors=0,
            steps=[],
            route="",
            hits=0,
        )
        self.root = None
        self.done = False
        if configured():
            try:
                self.root = client().start_observation(
                    name="mall." + channel, trace_context={"trace_id": self.row.id}
                )
            except Exception:
                logger.warning("Langfuse 初始化失败")

    def finish(self, data=None, status="error"):
        if self.done:
            return
        self.done = True
        row = self.row
        row.elapsed = round((perf_counter() - self.start) * 1000)
        row.outcome = status
        if data is not None:
            row.outcome = "cached" if data.get("cached") else data.get("mode", "ok")
            row.steps = data.get("steps", [])
            if row.channel == "evaluation":
                score = data["score"]
                label = f'{data["version"]} · 第 {data["case"]+1} 题 · '
                label += "未评分" if score is None else f"{score} 分"
                row.steps = [
                    {
                        "label": label + " · " + data["reason"],
                        "ms": row.elapsed,
                        "status": "ok" if score == 100 else "unscored" if score is None else "miss",
                        "calls": row.calls,
                        "reported": row.reported,
                        "input": row.input_tokens,
                        "output": row.output_tokens,
                    }
                ]
            if any(s["status"] == "error" for s in row.steps):
                row.outcome = "partial"
            if row.outcome == "extract" and row.calls:
                row.outcome = "fallback"
        if row.calls and row.calls == row.reported:
            row.cost = estimate(row)
        if self.root:
            try:
                self.root.update(
                    metadata={
                        "outcome": row.outcome,
                        "elapsed_ms": row.elapsed,
                        "route": row.route,
                        "hits": row.hits,
                        "tools": row.tools,
                        "errors": row.tool_errors,
                        "calls": row.calls,
                        "reported": row.reported,
                        "input_tokens": row.input_tokens,
                        "output_tokens": row.output_tokens,
                        "first_ms": row.first_ms,
                        "steps": row.steps,
                    }
                ).end()
            except Exception:
                logger.warning("Langfuse 上报失败")
        try:
            persist(row)
            if data is not None:
                data["runId"] = row.id
        except Exception as exc:
            logger.warning("AI 指标保存失败 %s", type(exc).__name__)


@contextmanager
def observe(kind, name):
    meter = current.get()
    span = None
    if meter and meter.root:
        before = (meter.row.reported, meter.row.input_tokens, meter.row.output_tokens)
        try:
            params = {"model": meter.row.model} if kind == "generation" else {}
            span = meter.root.start_observation(name=name, as_type=kind, **params)
        except Exception:
            logger.warning("子追踪初始化失败")
    try:
        yield
    finally:
        if span:
            try:
                if kind == "generation" and meter.row.reported > before[0]:
                    span.update(
                        model=meter.row.model,
                        usage_details={
                            "input": meter.row.input_tokens - before[1],
                            "output": meter.row.output_tokens - before[2],
                        },
                    )
                span.end()
            except Exception:
                logger.warning("子追踪结束失败")


def estimate(row):
    incoming = settings.ai_input_cny_per_million
    outgoing = settings.ai_output_cny_per_million
    if incoming is not None and outgoing is not None:
        return (row.input_tokens * incoming + row.output_tokens * outgoing) / 1_000_000
    return None


class BudgetExceeded(Exception):
    """本请求已达到后续调用的截止条件。"""


def model_call():
    if meter := current.get():
        row = meter.row
        if (
            row.calls >= settings.ai_request_calls
            or row.input_tokens + row.output_tokens >= settings.ai_request_tokens
            or (
                settings.ai_request_cny is not None
                and (estimate(row) or 0) >= settings.ai_request_cny
            )
        ):
            raise BudgetExceeded
        row.calls += 1


def actual_model(reply):
    model = (getattr(reply, "response_metadata", None) or {}).get("model_name")
    meter = current.get()
    if meter and isinstance(model, str) and model.strip():
        meter.row.model = model.strip()[:128]


def usage(reply):
    actual_model(reply)
    meter = current.get()
    meta = getattr(reply, "usage_metadata", None)
    if (
        meter
        and meta
        and all(
            isinstance(meta.get(k), int) and meta[k] >= 0 for k in ("input_tokens", "output_tokens")
        )
    ):
        meter.row.input_tokens += meta["input_tokens"]
        meter.row.output_tokens += meta["output_tokens"]
        meter.row.reported += 1


def measured(login, channel, call):
    meter = Meter(login, channel)
    token = current.set(meter)
    try:
        data = call()
        meter.finish(data)
        return data
    finally:
        current.reset(token)
        meter.finish()


def stream(login, events):
    meter = Meter(login, "stream")
    try:
        while True:
            # Starlette 可能在不同工作线程中取出各个 SSE 事件。
            token = current.set(meter)
            try:
                name, data = next(events)
            finally:
                current.reset(token)
            if name == "preview" and meter.row.first_ms is None:
                meter.row.first_ms = round((perf_counter() - meter.start) * 1000)
            if name == "done":
                meter.finish(data)
            yield name, data
            if name == "done":
                return
    except GeneratorExit:
        meter.finish(status="cancelled")
        raise
    finally:
        meter.finish()
