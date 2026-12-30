from types import SimpleNamespace

import pytest
from langchain_core.messages import AIMessage, ToolMessage

from app.modules.ai import llm


def request(*calls):
    return AIMessage(
        content="",
        tool_calls=[
            {"id": str(i), "name": name, "args": args} for i, (name, args) in enumerate(calls)
        ],
    )


@pytest.fixture
def model(monkeypatch):
    replies, seen = [], []

    def bind(tools):
        def invoke(messages):
            seen.append(({t.name for t in tools}, list(messages)))
            reply = replies.pop(0)
            reply.usage_metadata = {"input_tokens": 10, "output_tokens": 2, "total_tokens": 12}
            return reply

        return SimpleNamespace(invoke=invoke)

    monkeypatch.setattr(llm, "build_chat_model", lambda: SimpleNamespace(bind_tools=bind))
    return replies, seen


def test_two_specialists(client, buyer_headers, model):
    replies, seen = model
    replies.extend(
        [
            request(
                ("consult_products", {"task": "比较耳机"}), ("consult_guide", {"task": "取消订单"})
            ),
            request(("search_products", {"keyword": "耳机"})),
            AIMessage(content="耳机报告"),
            request(("lookup_policy", {"question": "取消订单"})),
            AIMessage(content="政策报告"),
            AIMessage(content="综合回答"),
        ]
    )
    result = client.post(
        "/api/app/ai/chat",
        headers=buyer_headers,
        json={"message": "比较耳机并说明取消订单规则，主管专用信息"},
    ).json()["data"]
    assert result["answer"] == "综合回答"
    outer = [s for s in result["steps"] if not s.get("nested")]
    assert sum(s["input"] for s in outer) == 60
    assert [s["output"] for s in outer if s["agent"] == "商品专家"] == [4]
    assert seen[1][0] == {"search_products"} and seen[3][0] == {"lookup_policy"}
    assert all("主管专用信息" not in str(messages) for _, messages in seen[1:-1])
    assert "耳机" in seen[2][1][-1].content and "cancel" in seen[4][1][-1].content
    reports = [m.content for m in seen[-1][1] if isinstance(m, ToolMessage)]
    assert "耳机报告" in reports[0] and "政策报告" in reports[1]
    assert "_steps" not in str(reports)
    labels = [s["label"] for s in result["steps"]]
    assert "商品专家 · 搜索商品" in labels and "知识库专家 · 检索购物指南" in labels


def test_operations(client, admin_headers, model):
    replies, seen = model
    replies.extend(
        [
            request(("consult_operations", {"task": "销量和低库存"})),
            request(("sales_snapshot", {})),
            AIMessage(content="库存报告"),
            AIMessage(content="补货建议"),
        ]
    )
    data = client.post(
        "/api/admin/ai/chat", headers=admin_headers, json={"message": "分析销量和低库存"}
    ).json()["data"]
    assert seen[1][0] == {"sales_snapshot"}
    assert "lowStock" in seen[2][1][-1].content and "topSales" in seen[2][1][-1].content
    assert "库存报告" in seen[-1][1][-1].content
    assert not data["actions"]


def test_shared_budget(client, buyer_headers, model):
    replies, seen = model
    replies.extend(
        [
            request(("consult_products", {"task": "比较耳机"})),
            request(("search_products", {"keyword": "耳机"})),
            AIMessage(content="耳机报告"),
            request(*[("list_my_orders", {})] * 7),
        ]
    )
    data = client.post(
        "/api/app/ai/chat", headers=buyer_headers, json={"message": "比较耳机"}
    ).json()["data"]
    assert data["steps"][-1]["label"] == "超出工具调用上限"
    assert len(seen) == 4


def test_reject_nested_write_and_repeat(client, admin_headers, model):
    replies, seen = model
    call = ("consult_operations", {"task": "库存"})
    replies.extend(
        [
            request(call, call),
            request(("propose_update_stock", {})),
            AIMessage(content="不可信结论"),
            AIMessage(content="无法核实"),
        ]
    )
    result = client.post(
        "/api/admin/ai/chat", headers=admin_headers, json={"message": "查询库存"}
    ).json()["data"]
    assert not result["actions"]
    assert "不可信结论" not in str(seen[-1][1])
    assert "权限" in seen[2][1][-1].content
    assert sum(s["status"] == "error" for s in result["steps"]) == 2
