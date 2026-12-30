import asyncio
import os
import sys

import numpy as np
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from app.modules.ai.vector_store import lookup


def test_stdio(client):
    async def check():
        env = {**os.environ, "GUIDE_HYBRID": "false", "DEEPSEEK_API_KEY": ""}
        params = StdioServerParameters(
            command=sys.executable, args=["-m", "app.mcp_server"], env=env
        )
        async with stdio_client(params) as streams, ClientSession(*streams) as session:
            await session.initialize()
            tools = (await session.list_tools()).tools
            assert {t.name for t in tools} == {"search_products", "search_guide"}
            result = await session.call_tool("search_products", {"keyword": "耳机", "limit": 1})
            assert not result.isError and result.structuredContent["count"] == 1
            bad = await session.call_tool("search_products", {"limit": 11})
            assert bad.isError
            guide = await session.call_tool("search_guide", {"question": "取消订单"})
            assert not guide.isError and guide.structuredContent["sources"]

    asyncio.run(asyncio.wait_for(check(), timeout=45))


def test_vector_sync(tmp_path):
    class Encoder:
        def embed(self, texts):
            calls.extend(texts)
            return np.array([[1, 0] if t.startswith("a") else [0, 1] for t in texts])

    calls = []
    encoder = Encoder()
    path = tmp_path / "test.db"
    docs = {"1": "abc", "2": "xyz"}
    assert lookup(path, docs, encoder, "a") == ["1"]
    calls.clear()
    assert lookup(path, docs, encoder, "x") == ["2"]
    assert calls == ["x"]
    docs["1"] = "xyz"
    del docs["2"]
    assert lookup(path, docs, encoder, "x") == ["1"]
    assert lookup(path, docs, encoder, "a") == []
    calls.clear()
    lookup(path, docs, encoder, rebuild=True)
    assert calls == ["xyz"]
