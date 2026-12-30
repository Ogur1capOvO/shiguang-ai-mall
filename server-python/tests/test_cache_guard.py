"""P2：商城读缓存、写后失效、接口限流、定时任务。"""

import uuid

from app.core import cache
from app.core.config import settings
from app.jobs import scheduler


def test_home_cache_hit_then_invalidated(client, admin_headers):
    """首次回源（MISS）、再次命中（HIT）、后台写操作后失效（MISS）。"""
    cache.reset_local()
    first = client.get("/api/shop/home")
    assert first.headers.get("X-Cache") == "MISS"
    second = client.get("/api/shop/home")
    assert second.headers.get("X-Cache") == "HIT"

    created = client.post(
        "/api/admin/categories",
        json={"name": f"缓存失效{uuid.uuid4().hex[:6]}", "iconText": "缓"},
        headers=admin_headers,
    )
    assert created.status_code == 200, created.text
    category_id = created.json()["data"]["id"]
    try:
        third = client.get("/api/shop/home")
        assert third.headers.get("X-Cache") == "MISS"
    finally:
        client.delete(f"/api/admin/categories/{category_id}", headers=admin_headers)


def test_login_rate_limited(client, monkeypatch):
    """登录接口按 IP 固定窗口限流，超限 429。"""
    cache.reset_local()
    monkeypatch.setattr(settings, "login_limit_per_minute", 2)
    payload = {"account": "19900000000", "password": "wrong-password"}
    codes = [client.post("/api/auth/user/login", json=payload).status_code for _ in range(3)]
    assert codes[:2] == [400, 400]
    assert codes[2] == 429


def test_order_rate_limited(client, buyer_headers, monkeypatch):
    """下单接口按 IP 限流，超限直接 429（不会打到业务层）。"""
    cache.reset_local()
    monkeypatch.setattr(settings, "order_limit_per_minute", 1)
    first = client.post("/api/app/orders", json={}, headers=buyer_headers)
    second = client.post("/api/app/orders", json={}, headers=buyer_headers)
    assert first.status_code != 429
    assert second.status_code == 429


def test_scheduler_tick_runs():
    """定时任务可独立执行并返回统计。"""
    closed, purged = scheduler.tick()
    assert closed >= 0
    assert purged >= 0
