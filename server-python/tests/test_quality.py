from types import SimpleNamespace

from app.modules.ai import guide, quality


def test_score():
    assert quality.grade(None, [], {"mode": "no_match"})[0] == 100
    assert quality.grade(None, [], {"mode": "invalid"})[0] == 0
    assert quality.grade(None, [], {"mode": "generated"})[0] == 0
    assert quality.grade("pay", [], {"mode": "no_match"})[0] == 0
    assert quality.grade("pay", [], {"mode": "extract"})[0] is None
    result = {"mode": "generated", "sources": [{"id": "pay"}], "answer": "待付款"}
    assert quality.grade("pay", ["待发货"], result)[0] == 0
    assert quality.grade("cancel", [], result)[0] == 0


def test_compare(client, admin_headers, buyer_headers, monkeypatch):
    url = "/api/admin/ai/quality?case=0&version="
    assert client.post(url + "v1", headers=buyer_headers).status_code == 403
    prompts = []

    def invoke(messages):
        prompts.append(messages)
        return SimpleNamespace(content='{"answer":"待付款和待发货","ids":["cancel"]}')

    model = SimpleNamespace(bind=lambda **kw: SimpleNamespace(invoke=invoke))
    monkeypatch.setattr(guide.settings, "deepseek_api_key", "test")
    monkeypatch.setattr(guide.llm, "build_chat_model", lambda **kw: model)
    for version in guide.PROMPTS:
        row = client.post(url + version, headers=admin_headers).json()["data"]
        assert row["score"] == 100 and row["version"] == version
    assert prompts[0][0].content != prompts[1][0].content
    assert prompts[0][1].content == prompts[1][1].content
    history = client.get("/api/admin/ai/overview?channel=evaluation", headers=admin_headers)
    recent = history.json()["data"]["recent"]
    saved = next(r for r in recent if r["id"] == row["runId"])
    assert "v2 · 第 1 题 · 100 分" in saved["steps"][0]["label"]
    assert "待付款和待发货" not in str(saved)
    monkeypatch.setattr(guide.settings, "deepseek_api_key", "")
    assert client.post(url + "v1", headers=admin_headers).status_code == 503
