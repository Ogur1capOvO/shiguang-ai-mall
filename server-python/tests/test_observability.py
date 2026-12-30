"""P3：request-id、结构化日志、/metrics、审计日志、票据吊销与上传内容嗅探。"""

import base64
import json
import logging
from pathlib import Path

from sqlalchemy import delete, select

from app.core.config import settings
from app.core.logging import JsonFormatter
from app.db.models.audit import AuditLog
from app.db.session import SessionLocal

BUYER = {"account": "13800004210", "password": "123456"}

PNG_1X1 = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8DwHwAFAAH/q842iQAAAABJRU5ErkJggg=="
)


def _login(client) -> str:
    """登录拿一张全新票据（避免吊销影响会话级夹具）。"""
    resp = client.post("/api/auth/user/login", json=BUYER)
    assert resp.status_code == 200, resp.text
    return resp.json()["data"]["token"]


def test_request_id_echoed_and_generated(client):
    """外部传入合法 request-id 原样回显；不传则自动生成。"""
    given = "test-trace-0001"
    resp = client.get("/api/health", headers={"X-Request-Id": given})
    assert resp.headers.get("X-Request-Id") == given

    auto = client.get("/api/health")
    assert len(auto.headers.get("X-Request-Id", "")) == 32


def test_metrics_endpoint(client):
    """/metrics 暴露 Prometheus 指标。"""
    resp = client.get("/metrics")
    assert resp.status_code == 200
    assert "http_requests_total" in resp.text


def test_admin_write_writes_audit_log(client, admin_headers):
    """后台写操作落审计表，可按 request-id / account_id 追溯。"""
    request_id = "test-audit-0001"
    created = client.post(
        "/api/admin/categories",
        json={"name": "审计分类", "iconText": "审"},
        headers={**admin_headers, "X-Request-Id": request_id},
    )
    assert created.status_code == 200, created.text
    category_id = created.json()["data"]["id"]
    try:
        with SessionLocal() as db:
            row = db.scalar(select(AuditLog).where(AuditLog.request_id == request_id))
        assert row is not None
        assert row.method == "POST"
        assert row.path == "/api/admin/categories"
        assert row.status == 200
        assert row.account_id is not None and row.account_id > 0
    finally:
        client.delete(f"/api/admin/categories/{category_id}", headers=admin_headers)
        with SessionLocal() as db:
            db.execute(delete(AuditLog).where(AuditLog.request_id == request_id))
            db.commit()


def test_logout_revokes_token(client):
    """登出后同一票据再访问返回 401。"""
    token = _login(client)
    headers = {"Authorization": f"Bearer {token}"}
    assert client.get("/api/auth/me", headers=headers).status_code == 200

    assert client.post("/api/auth/logout", headers=headers).status_code == 200
    assert client.get("/api/auth/me", headers=headers).status_code == 401


def test_refresh_rotates_token(client):
    """续期返回新票据，旧票据立即失效。"""
    token = _login(client)
    old_headers = {"Authorization": f"Bearer {token}"}
    refreshed = client.post("/api/auth/refresh", headers=old_headers)
    assert refreshed.status_code == 200, refreshed.text
    new_token = refreshed.json()["data"]["token"]
    assert new_token and new_token != token

    assert client.get("/api/auth/me", headers=old_headers).status_code == 401
    assert (
        client.get("/api/auth/me", headers={"Authorization": f"Bearer {new_token}"}).status_code
        == 200
    )


def test_upload_rejects_fake_image(client, admin_headers):
    """后缀合法但内容不是图片，按 400 拒绝且不落盘。"""
    resp = client.post(
        "/api/admin/upload",
        files={"file": ("fake.png", b"not-an-image-at-all", "image/png")},
        headers=admin_headers,
    )
    assert resp.status_code == 400
    assert "图片内容" in resp.json()["message"]


def test_upload_accepts_real_png(client, admin_headers):
    """真实 PNG 正常保存，返回 /files 路径。"""
    resp = client.post(
        "/api/admin/upload",
        files={"file": ("real.png", PNG_1X1, "image/png")},
        headers=admin_headers,
    )
    assert resp.status_code == 200, resp.text
    url = resp.json()["data"]["url"]
    assert url.startswith("/files/") and url.endswith(".png")
    target = Path(settings.upload_dir).resolve() / url.removeprefix("/files/")
    try:
        assert target.exists()
    finally:
        target.unlink(missing_ok=True)


def test_json_formatter_contains_request_id():
    """日志格式化输出单行 JSON，带 request_id 与业务字段。"""
    record = logging.LogRecord("mall", logging.INFO, __file__, 1, "下单成功", None, None)
    record.request_id = "trace-abc"
    record.account_id = 42
    record.cost_ms = 7
    payload = json.loads(JsonFormatter().format(record))
    assert payload["message"] == "下单成功"
    assert payload["request_id"] == "trace-abc"
    assert payload["account_id"] == 42
    assert payload["cost_ms"] == 7
