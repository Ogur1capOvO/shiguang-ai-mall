"""独立进程运行 python -m scripts.accept_ai。仅 --live 调用已配置的云模型。"""

import argparse
import base64
import json
import os
import secrets
import sqlite3
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text


def verify(client, live):
    def call(method, path, headers=None, **kwargs):
        resp = client.request(method, "/api/" + path, headers=headers, **kwargs)
        if resp.status_code != 200:
            raise RuntimeError(f"{method} {path.split('/actions/')[0]} HTTP {resp.status_code}")
        return resp.json()["data"]

    def login(role, account, password):
        data = call("POST", f"auth/{role}/login", json={"account": account, "password": password})
        return {"Authorization": "Bearer " + data["token"]}

    buyer = login("user", "13800004210", "123456")
    admin = login("admin", "admin@shiguang.com", "admin123")
    doc = call(
        "POST",
        "admin/knowledge",
        admin,
        json={
            "title": "星露礼盒刻字",
            "category": "个性定制",
            "content": "星露礼盒提供免费刻字服务。每个礼盒最多刻六个汉字，定稿后无法更改。",
        },
    )
    key = doc["id"]
    call("PUT", f"admin/knowledge/{key}/publication", admin, json={"published": True, "version": 1})
    res = client.post(
        "/api/app/ai/guide/stream", headers=buyer, json={"message": "星露礼盒能刻几个汉字？"}
    )
    events = res.text.splitlines()
    assert res.status_code == 200 and "event: done" in events
    guide = json.loads(events[events.index("event: done") + 1].removeprefix("data: "))
    assert guide["retrieval"] == "rerank" and guide["sources"][0]["id"] == key + "-1"
    with closing(sqlite3.connect(os.environ["GUIDE_VECTOR_PATH"])) as vectors:
        assert (
            vectors.execute(
                "SELECT length(embedding) FROM chunks WHERE id=?", (key + "-1",)
            ).fetchone()[0]
            > 0
        )
    print("PASS sqlite-vec persisted knowledge chunk")
    if live:
        assert guide["mode"] == "generated" and "event: preview" in events
        assert "六" in guide["answer"] or "6" in guide["answer"]
    else:
        assert guide["mode"] == "extract"
    call("PUT", "app/ai/feedback/" + guide["runId"], buyer, json={"score": 1})
    print("PASS knowledge / retrieval / SSE / feedback")
    photo = Path("../public/images/headphone.jpg").read_bytes()
    result = call("POST", "shop/vision/search", files={"file": ("ear.jpg", photo)})
    top = result["items"][0]
    assert top["cover"] == "/images/headphone.jpg" and result["label"] == "耳机"
    assert all(item["similarity"] >= 0.88 for item in result["items"])
    draft = call(
        "POST", "admin/vision/suggest", admin, json={"cover": top["cover"], "rewrite": live}
    )
    assert "耳机" in draft["name"] and bool(draft.get("generated")) == live
    print("PASS CLIP / listing draft")
    if live:
        call("PUT", "app/ai/preference", buyer, json={"content": "预算 350 元，喜欢黑色耳机"})
        first = call(
            "POST",
            "app/ai/chat",
            buyer,
            json={"message": "按我的预算搜索耳机，给出名称价格，只推荐一款。", "saveHistory": True},
        )
        assert "299" in first["answer"] and "199" not in first["answer"]
        second = call(
            "POST",
            "app/ai/chat",
            buyer,
            json={
                "message": "刚才那款还有多少库存？请重新查商品。",
                "conversationId": first["conversationId"],
                "version": first["version"],
            },
        )
        assert str(top["stock"]) in second["answer"].replace(",", "")
        pid = top["id"]
        plan = call(
            "POST",
            "admin/ai/chat",
            admin,
            json={"message": f"请为商品 ID {pid} 生成下架草案，等待我确认。"},
        )
        assert len(plan["actions"]) == 1
        action = plan["actions"][0]
        status = call("POST", "admin/ai/actions/" + action["token"], admin, json={"approve": False})
        assert status["status"] == "cancelled"
        assert not call("GET", f"shop/products/{pid}")["product"]["offShelf"]
        print("PASS buyer memory / product lookup / cancelled approval")
    recent = call("GET", "admin/ai/overview", admin)["recent"]
    assert any(row["id"] == guide["runId"] and row["feedback"] == 1 for row in recent)
    if live:
        assert all(row["reported"] == row["calls"] > 0 for row in recent)
    print(
        "PASS monitoring",
        len(recent),
        "requests",
        sum(r["input"] + r["output"] for r in recent),
        "tokens",
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--live", action="store_true", help="使用演示数据请求配置的模型，可能产生费用"
    )
    args = parser.parse_args()
    name = "mall_qa_" + secrets.token_hex(8)
    with TemporaryDirectory() as folder:
        os.environ.update(
            MYSQL_DB=name,
            SEED_ENABLED="true",
            UPLOAD_DIR=str(Path(folder) / "uploads"),
            LANGFUSE_ENABLED="false",
            REDIS_URL="",
            KAFKA_BOOTSTRAP_SERVERS="",
            SENTRY_DSN="",
            LOG_LEVEL="WARNING",
            GUIDE_HYBRID="true",
            GUIDE_VECTOR_PATH=str(Path(folder) / "guide.db"),
            JWT_SECRET=base64.b64encode(os.urandom(48)).decode(),
        )
        if not args.live:
            os.environ["DEEPSEEK_API_KEY"] = ""
        from app.core.config import settings

        if (
            settings.mysql_db != name
            or settings.mysql_host not in {"127.0.0.1", "localhost"}
            or settings.app_env != "dev"
        ):
            raise RuntimeError("仅支持本机开发库")
        if args.live and not settings.deepseek_api_key.strip():
            raise RuntimeError("缺少模型密钥")
        from app.db.session import engine
        from app.main import app

        master = create_engine(settings.database_url(with_db=False), isolation_level="AUTOCOMMIT")
        with master.connect() as conn:
            conn.execute(
                text(f"CREATE DATABASE `{name}` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci")
            )
            try:
                with TestClient(app) as client:
                    verify(client, args.live)
            finally:
                engine.dispose()
                conn.execute(text(f"DROP DATABASE `{name}`"))
                print("Temporary database removed")


if __name__ == "__main__":
    main()
