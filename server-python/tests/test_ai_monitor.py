from types import SimpleNamespace

import pytest
from langchain_core.messages import AIMessage

from app.core.config import settings
from app.modules.ai import llm, metrics


def test_usage_and_feedback(client, buyer_headers, admin_headers, monkeypatch):
    monkeypatch.setattr(settings, "ai_input_cny_per_million", 2)
    monkeypatch.setattr(settings, "ai_output_cny_per_million", 4)
    replies = iter(
        [
            AIMessage(
                content="",
                tool_calls=[{"name": "list_my_orders", "args": {}, "id": "x"}],
                usage_metadata={"input_tokens": 10, "output_tokens": 5, "total_tokens": 15},
            ),
            AIMessage(
                content="不可展示的内容",
                response_metadata={"model_name": "served-model"},
                usage_metadata={"input_tokens": 50, "output_tokens": 15, "total_tokens": 65},
            ),
        ]
    )
    model = SimpleNamespace(
        bind_tools=lambda tools: SimpleNamespace(invoke=lambda messages: next(replies))
    )
    monkeypatch.setattr(llm, "build_chat_model", lambda: model)
    r = client.post("/api/app/ai/chat", json={"message": "私密问题"}, headers=buyer_headers)
    run = r.json()["data"]["runId"]
    url = "/api/app/ai/feedback/" + run
    assert client.put(url, headers=admin_headers, json={"score": 1}).status_code == 404
    for score in (1, 0, -1):
        assert (
            client.put(url, headers=buyer_headers, json={"score": score}).json()["data"]["score"]
            == score
        )
    admin = "/api/admin/ai/overview?channel=buyer"
    assert client.get(admin, headers=buyer_headers).status_code == 403
    response = client.get(admin, headers=admin_headers)
    assert response.status_code == 200, response.text
    assert "私密问题" not in response.text and "不可展示的内容" not in response.text
    data = response.json()["data"]
    row = next(r for r in data["recent"] if r["id"] == run)
    assert row["model"] == "served-model"
    assert row["calls"] == row["reported"] == 2
    assert row["cost"] == pytest.approx(0.0002)
    assert row["feedback"] == -1 and data["daily"][-1]["tools"] >= 1
    monkeypatch.setattr(settings, "guide_hybrid", False)
    report = client.post("/api/admin/ai/evaluate", headers=admin_headers).json()["data"]
    assert len(report) == 12 and report[0]["route"] == "bm25"


def test_export_and_faults(monkeypatch):
    records = []
    monkeypatch.setattr(metrics, "persist", records.append)
    monkeypatch.setattr(metrics, "configured", lambda: True)
    monkeypatch.setattr(metrics, "client", lambda: spy)
    sent = []
    spy = SimpleNamespace(
        start_observation=lambda **kw: spy,
        update=lambda **kw: sent.append(kw) or spy,
        end=lambda: None,
    )
    login = SimpleNamespace(id=7)

    def response():
        with metrics.observe("generation", "agent.model"):
            metrics.model_call()
        return {"answer": "sensitive"}

    metrics.measured(login, "buyer", response)
    assert "sensitive" not in str(sent)
    assert records[0].cost is None
    with pytest.raises(ValueError):
        metrics.measured(login, "admin", lambda: int("bad"))
    assert records[-1].outcome == "error"

    def events():
        metrics.model_call()
        yield "preview", {"text": "test"}
        yield "done", {"mode": "extract"}

    assert list(metrics.stream(login, events()))[-1][1]["runId"] == records[-1].id
    assert records[-1].first_ms is not None and records[-1].outcome == "fallback"
    stream = metrics.stream(login, events())
    next(stream)
    stream.close()
    assert records[-1].outcome == "cancelled"
    monkeypatch.setattr(metrics, "persist", lambda r: int("bad"))
    assert metrics.measured(login, "buyer", response) == {"answer": "sensitive"}


def test_stream_final_usage(client, buyer_headers, admin_headers, monkeypatch):
    monkeypatch.setattr(settings, "guide_hybrid", False)
    monkeypatch.setattr(settings, "deepseek_api_key", "fake")
    chunks = [
        SimpleNamespace(content='{"answer":"可以取消","ids":["cancel"]}'),
        SimpleNamespace(content="", usage_metadata={"input_tokens": 16, "output_tokens": 9}),
    ]
    model = SimpleNamespace(bind=lambda **kw: SimpleNamespace(stream=lambda messages: iter(chunks)))
    monkeypatch.setattr(llm, "build_chat_model", lambda **kw: model)
    res = client.post(
        "/api/app/ai/guide/stream", headers=buyer_headers, json={"message": "怎么取消订单"}
    )
    assert "event: done" in res.text
    data = client.get("/api/admin/ai/overview?channel=stream", headers=admin_headers).json()["data"]
    row = next(r for r in data["recent"] if r["id"] in res.text)
    assert row["input"] == 16 and row["output"] == 9 and row["firstMs"] is not None
    assert row["route"] == "bm25" and row["hits"] > 0 and row["status"] == "generated"
