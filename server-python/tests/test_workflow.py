"""运行真实 LangGraph，用脚本化模型和工具验证有界工作流。"""

import json
from types import SimpleNamespace

import pytest
from langchain_core.messages import AIMessage, ToolMessage

from app.core.errors import BizError
from app.modules.ai import chat


class Script:
    def __init__(self, *replies):
        self.replies = iter(replies)
        self.seen = []

    def bind_tools(self, tools):
        return self

    def invoke(self, messages):
        self.seen = list(messages)
        reply = next(self.replies)
        if isinstance(reply, Exception):
            raise reply
        return reply


def plan(*names):
    return AIMessage(
        content="",
        tool_calls=[{"id": str(i), "name": name, "args": {}} for i, name in enumerate(names)],
    )


def test_compound_query_and_rejection():
    called = []

    def tool(name):
        return SimpleNamespace(
            name=name, invoke=lambda args: called.append(name) or {"data": "private"}
        )

    model = Script(
        plan("search_products", "list_my_orders", "propose_ship_order", "unknown"),
        AIMessage(content="查询完成"),
    )
    result = chat.run(
        model,
        [tool(n) for n in ["search_products", "list_my_orders", "propose_ship_order"]],
        "prompt",
        "查商品和订单",
    )
    assert called == ["search_products", "list_my_orders"]
    assert [s["status"] for s in result["steps"]] == ["ok", "ok", "ok", "error", "error", "ok"]
    assert "private" not in json.dumps(result)
    assert len([m for m in model.seen if isinstance(m, ToolMessage)]) == 4


def test_retry_does_not_replay_draft(monkeypatch):
    monkeypatch.setattr(chat, "sleep", lambda _: None)
    called = []
    name = "propose_update_stock"

    def invoke(args):
        called.append(args)
        return {"status": "pending", "token": "private-token", "summary": "草案"}

    model = Script(plan(name), TimeoutError(), plan(name), AIMessage(content="等待确认"))
    result = chat.run(
        model, [SimpleNamespace(name=name, invoke=invoke)], "prompt", "变更", admin=True
    )
    assert len(called) == len(result["actions"]) == 1
    assert "private-token" not in str(model.seen)
    assert "private-token" not in str(result["steps"])
    assert [s["status"] for s in result["steps"]].count("retry") == 1
    assert result["steps"][-1]["status"] == "pending"


def test_draft_survives_model_error():
    name = "propose_cancel_order"
    tool = SimpleNamespace(name=name, invoke=lambda args: {"status": "pending", "token": "abc"})
    result = chat.run(Script(plan(name), ValueError()), [tool], "prompt", "取消", admin=True)
    assert result["actions"][0]["token"] == "abc"
    assert "确认" in result["answer"]


def test_limits(monkeypatch):
    monkeypatch.setattr(chat.settings, "ai_max_steps", 1)
    result = chat.run(Script(plan("unknown")), [], "prompt", "问题")
    assert result["answer"] == chat.FALLBACK
    result = chat.run(Script(plan(*(["unknown"] * 9))), [], "prompt", "问题")
    assert result["answer"] == chat.FALLBACK and len(result["steps"]) == 1
    monkeypatch.setattr(chat, "sleep", lambda _: None)
    with pytest.raises(BizError) as exc:
        chat.run(Script(TimeoutError(), TimeoutError()), [], "prompt", "问题")
    assert exc.value.code == 503
