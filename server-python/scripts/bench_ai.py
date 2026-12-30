"""离线 ASGI 对照压测。无外部请求、用户数据、模型费用和数据库写入。"""

import argparse
import asyncio
import os
from math import ceil
from time import perf_counter, sleep
from types import SimpleNamespace
from unittest.mock import patch

import httpx
from fastapi import FastAPI


async def run(n, concurrency, delay):
    os.environ.update(
        LANGFUSE_ENABLED="false",
        REDIS_URL="",
        GUIDE_HYBRID="false",
        DEEPSEEK_API_KEY="offline",
        AI_FALLBACK_MODEL="",
    )
    from app.core.config import settings
    from app.core.deps import require_login
    from app.modules.ai import faq, guide, router

    app = FastAPI()
    app.include_router(router.app_router)
    app.dependency_overrides[require_login] = lambda: SimpleNamespace(id=1)
    app.dependency_overrides[router.knowledge.corpus] = lambda: guide.DOCS
    questions = ["如何取消订单", "怎么取消订单", "订单怎么取消"]

    def invoke(messages):
        sleep(delay / 1000)
        return SimpleNamespace(content='{"answer":"待付款可取消","ids":["cancel"]}')

    model = SimpleNamespace(bind=lambda **kw: SimpleNamespace(invoke=invoke))
    gate = asyncio.Semaphore(concurrency)
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://local"
    ) as client:

        async def one(i):
            async with gate:
                start = perf_counter()
                res = await client.post("/api/app/ai/guide", json={"message": questions[i % 3]})
                res.raise_for_status()
                row = res.json()["data"]
                if row["mode"] != "generated" or row["sources"][0]["id"] != "cancel":
                    raise RuntimeError("回答或引用不符合预期")
                return (perf_counter() - start) * 1000, int(row.get("cached", False))

        with (
            patch.object(router.cache, "allow", return_value=True),
            patch.object(router.metrics, "persist", lambda row: None),
            patch.object(guide.llm, "build_chat_model", lambda: model),
        ):
            for ttl in (0, 300):
                settings.guide_cache_seconds = ttl
                faq._entries.clear()
                await one(0)
                start = perf_counter()
                rows = await asyncio.gather(*(one(i) for i in range(n)))
                rate = n / (perf_counter() - start)
                times = sorted(t for t, _ in rows)
                print(
                    f"ttl={ttl} n={n} hits={sum(h for _,h in rows)} rps={rate:.1f} "
                    f"p50={times[ceil(n*.5)-1]:.1f}ms p95={times[ceil(n*.95)-1]:.1f}ms"
                )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--requests", type=int, default=120)
    parser.add_argument("--concurrency", type=int, default=8)
    parser.add_argument("--delay-ms", type=int, default=80)
    args = parser.parse_args()
    if not 1 <= args.concurrency <= 64 or not 1 <= args.requests <= 10000 or args.delay_ms < 0:
        parser.error("并发数 1–64，请求数 1–10000，延迟不能为负")
    asyncio.run(run(args.requests, args.concurrency, args.delay_ms))
