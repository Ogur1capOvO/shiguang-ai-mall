from types import SimpleNamespace

import numpy as np
import pytest

from app.core.errors import BizError
from app.modules.ai import vision

SEARCH = "/api/shop/vision/search"
SUGGEST = "/api/admin/vision/suggest"


@pytest.fixture(autouse=True)
def isolate_vectors():
    vision.stored.cache_clear()
    yield
    vision.stored.cache_clear()


def test_input_and_roles(client, buyer_headers, admin_headers):
    assert client.post(SEARCH, files={"file": ("a.jpg", b"bad")}).status_code == 400
    with pytest.raises(BizError):
        vision.decode(b"x" * (vision.LIMIT + 1))
    assert not vision.local_file("/images/../../server-python/.env")
    assert not vision.local_file("https://example.com/x.jpg")
    body = {"cover": "https://example.com/x.jpg"}
    assert client.post(SUGGEST, json=body, headers=buyer_headers).status_code == 403
    assert client.post(SUGGEST, json=body, headers=admin_headers).status_code == 400


def test_search_and_draft(client, admin_headers, monkeypatch):
    monkeypatch.setattr(vision, "embed", lambda image: np.array([1.0, 0.0]))
    monkeypatch.setattr(vision, "classify", lambda vector: vision.LABELS[0])
    img = (vision.PUBLIC / "headphone.jpg").read_bytes()
    res = client.post(SEARCH, files={"file": ("demo.jpg", img)})
    assert res.status_code == 200, res.text
    items = res.json()["data"]["items"]
    assert items and len(items) == len({p["cover"] for p in items})
    assert all(p["stock"] > 0 for p in items)
    result = client.get("/api/shop/vision/similar/" + str(items[0]["id"])).json()["data"]
    assert all(item["cover"] != items[0]["cover"] for item in result)
    body = {"cover": "/images/headphone.jpg"}
    assert client.post(SUGGEST, headers=admin_headers, json=body).json()["data"]["label"] == "耳机"
    prompts = []

    def invoke(prompt):
        prompts.append(prompt)
        return SimpleNamespace(
            content='{"name":"耳机一副","subtitle":"听歌","description":"日常听歌时使用。"}'
        )

    monkeypatch.setattr(
        vision.llm,
        "build_chat_model",
        lambda: SimpleNamespace(bind=lambda **kw: SimpleNamespace(invoke=invoke)),
    )
    data = client.post(SUGGEST, headers=admin_headers, json={**body, "rewrite": True}).json()[
        "data"
    ]
    assert data["generated"] and data["name"] == "耳机一副"
    assert "headphone.jpg" not in prompts[0]
    monkeypatch.setattr(vision, "classify", lambda vector: None)
    assert client.post(SUGGEST, headers=admin_headers, json=body).status_code == 400


def test_clip_if_present(client, admin_headers):
    if not (vision.MODELS / "vision_model_quantized.onnx").exists():
        pytest.skip("未安装可选视觉模型")
    img = (vision.PUBLIC / "headphone.jpg").read_bytes()
    result = client.post(SEARCH, files={"file": ("demo.jpg", img)}).json()["data"]
    assert result["items"][0]["cover"] == "/images/headphone.jpg"
    assert result["label"] == "耳机"
    assert all(p["similarity"] >= 0.88 for p in result["items"])
    draft = client.post(SUGGEST, headers=admin_headers, json={"cover": "/images/speaker.jpg"})
    assert draft.json()["data"]["label"] == "音箱"
