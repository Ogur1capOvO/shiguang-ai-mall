"""后台其余模块：账号、会员、设置、优惠券、仪表盘、演示数据、上传。"""

import uuid


def test_account_page_and_crud(client, super_headers):
    page = client.get("/api/admin/accounts", headers=super_headers).json()["data"]
    assert page["summary"]["supers"] >= 1
    assert page["list"][0]["role"] == "super_admin"

    account = f"139{uuid.uuid4().int % 100000000:08d}"
    created = client.post(
        "/api/admin/accounts",
        json={"account": account, "password": "abc123456", "name": "单测账号", "role": "user"},
        headers=super_headers,
    )
    assert created.status_code == 200, created.text
    account_id = created.json()["data"]["id"]

    duplicated = client.post(
        "/api/admin/accounts",
        json={"account": account, "password": "abc123456", "role": "user"},
        headers=super_headers,
    )
    assert duplicated.status_code == 409

    disabled = client.patch(
        f"/api/admin/accounts/{account_id}/status", headers=super_headers
    ).json()["data"]
    assert disabled["status"] == "已禁用"

    enabled = client.patch(
        f"/api/admin/accounts/{account_id}/status",
        json={"status": "正常"},
        headers=super_headers,
    ).json()["data"]
    assert enabled["status"] == "正常"

    deleted = client.delete(f"/api/admin/accounts/{account_id}", headers=super_headers)
    assert deleted.status_code == 200


def test_member_page_and_toggle(client, admin_headers):
    page = client.get("/api/admin/members", headers=admin_headers).json()["data"]
    assert page["summary"]["total"] >= 12
    assert page["list"][0]["level"]

    target = next(item for item in page["list"] if item["status"] == "正常")
    toggled = client.patch(
        f"/api/admin/members/{target['accountId']}/status", headers=admin_headers
    ).json()["data"]
    assert toggled["status"] == "已禁用"
    client.patch(f"/api/admin/members/{target['accountId']}/status", headers=admin_headers)


def test_settings_get_and_update(client, admin_headers):
    current = client.get("/api/admin/settings", headers=admin_headers).json()["data"]
    assert current["name"]
    assert current["freeShipThreshold"] is not None

    updated = client.put(
        "/api/admin/settings",
        json={"name": "拾光市集", "slogan": "单测标语", "shippingFee": 6, "stockWarn": 88},
        headers=admin_headers,
    ).json()["data"]
    assert updated["slogan"] == "单测标语"
    assert float(updated["shippingFee"]) == 6
    assert updated["stockWarn"] == 88


def test_coupon_admin(client, admin_headers):
    page = client.get("/api/admin/coupons", headers=admin_headers).json()["data"]
    assert page["summary"]["total"] >= 4

    created = client.post(
        "/api/admin/coupons",
        json={"threshold": 200, "minus": 30},
        headers=admin_headers,
    )
    assert created.status_code == 200, created.text
    coupon = created.json()["data"]
    assert coupon["label"] == "满 200 减 30"

    invalid = client.post(
        "/api/admin/coupons", json={"threshold": 10, "minus": 30}, headers=admin_headers
    )
    assert invalid.status_code == 400

    toggled = client.patch(
        f"/api/admin/coupons/{coupon['id']}/status", headers=admin_headers
    ).json()["data"]
    assert toggled["status"] == "已停用"


def test_dashboard(client, admin_headers):
    data = client.get("/api/admin/dashboard", headers=admin_headers).json()["data"]
    assert len(data["kpis"]) == 4
    assert len(data["trend"]) == 14
    assert data["trend"][-1]["date"]
    assert isinstance(data["categoryShare"], list)
    assert len(data["top"]) <= 5
    assert "weekAmount" in data


def test_demo_status_and_reset(client, admin_headers):
    status = client.get("/api/admin/demo/status", headers=admin_headers).json()["data"]
    assert status["products"] >= 16
    assert status["datasource"] == "MySQL"

    reset = client.post("/api/admin/demo/reset", headers=admin_headers)
    assert reset.status_code == 200, reset.text
    data = reset.json()["data"]
    assert data["orders"] == 8
    assert data["coupons"] == 4


def test_upload_image(client, admin_headers):
    png = (
        b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06"
        b"\x00\x00\x00\x1f\x15\xc4\x89\x00\x00\x00\nIDATx\x9cc\x00\x01\x00\x00\x05"
        b"\x00\x01\r\n-\xb4\x00\x00\x00\x00IEND\xaeB`\x82"
    )
    uploaded = client.post(
        "/api/admin/upload",
        files={"file": ("cover.png", png, "image/png")},
        headers=admin_headers,
    )
    assert uploaded.status_code == 200, uploaded.text
    url = uploaded.json()["data"]["url"]
    assert url.startswith("/files/") and url.endswith(".png")

    served = client.get(url)
    assert served.status_code == 200

    rejected = client.post(
        "/api/admin/upload",
        files={"file": ("bad.txt", b"hello", "text/plain")},
        headers=admin_headers,
    )
    assert rejected.status_code == 400
