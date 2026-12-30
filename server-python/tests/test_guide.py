"""独立测试购物指南，不连接外部模型或数据库。"""

from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.deps import LoginAccount, require_login
from app.core.errors import register_error_handlers
from app.modules.ai import guide, router
from scripts.eval_guide import evaluate


class Model:
    def __init__(self, content):
        self.content = content

    def bind(self, **kwargs):
        assert kwargs["response_format"]["type"] == "json_object"
        return self

    def invoke(self, messages):
        assert "取消订单" in messages[1].content
        if self.content is None:
            raise TimeoutError
        return SimpleNamespace(content=self.content)


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setattr(router.metrics, "persist", lambda row: None)
    monkeypatch.setattr(guide.settings, "guide_hybrid", False)
    monkeypatch.setattr(guide.settings, "deepseek_api_key", "")
    monkeypatch.setattr(guide.llm, "build_chat_model", lambda **kw: pytest.fail("unexpected call"))


def test_retrieval():
    top1, hits, rejected = evaluate()
    assert top1 >= 0.9 and hits >= 0.95 and rejected >= 0.9
    assert len({d["id"] for d in guide.DOCS}) == len(guide.DOCS)
    assert all(d["path"] in {"/orders", "/cart"} for d in guide.DOCS)


def test_api(monkeypatch):
    app = FastAPI()
    register_error_handlers(app)
    app.include_router(router.app_router)
    app.dependency_overrides[router.knowledge.corpus] = lambda: guide.DOCS
    client = TestClient(app)
    url = "/api/app/ai/guide"
    body = {"message": "怎么取消订单"}
    assert client.post(url, json=body).status_code == 401
    app.dependency_overrides[require_login] = lambda: LoginAccount(1, "test", "test", "user")
    monkeypatch.setattr(router.cache, "allow", lambda *args: True)
    data = client.post(url, json=body).json()["data"]
    assert data["mode"] == "extract"
    assert data["sources"][0]["id"] == "cancel"
    monkeypatch.setattr(router.cache, "allow", lambda *args: False)
    assert client.post(url, json=body).status_code == 429


def test_no_match_skips_model(monkeypatch):
    monkeypatch.setattr(guide.settings, "deepseek_api_key", "fake")
    assert guide.answer("发票怎么开")["mode"] == "no_match"


@pytest.mark.parametrize(
    ("content", "mode"),
    [
        ('{"answer":"待付款可以取消","ids":["cancel","cancel"]}', "generated"),
        ('{"answer":"不知道","ids":[]}', "no_match"),
        ('{"answer":"虚构","ids":["reorder"]}', "extract"),
        ('{"answer":"虚构","ids":["fake"]}', "extract"),
        ("bad json", "extract"),
        (None, "extract"),
    ],
)
def test_generation(monkeypatch, content, mode):
    monkeypatch.setattr(guide.settings, "deepseek_api_key", "fake")
    monkeypatch.setattr(guide.llm, "build_chat_model", lambda **kw: Model(content))
    result = guide.answer("如何取消订单")
    assert result["mode"] == mode
    assert "虚构" not in result["answer"]
    assert [doc["id"] for doc in result["sources"]] == ([] if mode == "no_match" else ["cancel"])


def test_stream_api(monkeypatch):
    app = FastAPI()
    app.include_router(router.app_router)
    app.dependency_overrides[router.knowledge.corpus] = lambda: guide.DOCS
    app.dependency_overrides[require_login] = lambda: LoginAccount(1, "test", "test", "user")
    monkeypatch.setattr(router.cache, "allow", lambda *args: True)
    monkeypatch.setattr(guide.settings, "deepseek_api_key", "fake")

    class StreamingModel(Model):
        def stream(self, messages):
            for chunk in ['{"answer":"待付', '款可以取消","ids":["cancel"]}']:
                yield SimpleNamespace(content=chunk)

    monkeypatch.setattr(guide.llm, "build_chat_model", lambda **kw: StreamingModel(None))
    response = TestClient(app).post("/api/app/ai/guide/stream", json={"message": "取消订单"})
    assert response.headers["content-type"].startswith("text/event-stream")
    assert response.headers["X-Accel-Buffering"] == "no"
    assert 'event: preview\ndata: {"text": "待付"}' in response.text
    assert "event: done" in response.text
    assert '"mode": "generated"' in response.text


def test_retrieval_pipeline(monkeypatch):
    import numpy as np

    from app.modules.ai import retrieval

    monkeypatch.setattr(guide.settings, "guide_hybrid", True)
    monkeypatch.setattr(guide.settings, "guide_min_logit", -2.0)
    assert retrieval.fuse(["a", "b"], ["c", "b"]) == ["b", "a", "c"]
    monkeypatch.setattr(retrieval, "load", lambda name: None)
    assert guide.search("取消订单")[1] == "bm25"
    docs = guide.DOCS[:2]
    encoder = SimpleNamespace(embed=lambda texts: np.array([[0.0, 1.0]]))
    monkeypatch.setattr(retrieval, "index", lambda texts: np.eye(2))
    models = {"bge-zh": encoder}
    monkeypatch.setattr(retrieval, "load", models.get)
    assert retrieval.search("签收", docs, []) == ([docs[1]], "hybrid")

    def unavailable(*args):
        raise OSError("unavailable")

    monkeypatch.setattr(guide.settings, "guide_vector_path", "test.db")
    monkeypatch.setattr(retrieval, "persistent", unavailable)
    assert retrieval.search("签收", docs, []) == ([docs[1]], "hybrid")
    models["reranker"] = SimpleNamespace(run=lambda pairs: np.array([-5.0, 3.0]))
    assert retrieval.search("签收", docs, [docs[0]]) == ([docs[1]], "rerank")
