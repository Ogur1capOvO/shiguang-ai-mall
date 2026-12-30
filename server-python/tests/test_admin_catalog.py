"""后台分类与商品管理。"""

import uuid


def _categories(client, headers) -> list[dict]:
    return client.get("/api/admin/categories", headers=headers).json()["data"]["list"]


def test_category_crud(client, admin_headers):
    name = f"测试分类{uuid.uuid4().hex[:6]}"
    created = client.post(
        "/api/admin/categories", json={"name": name, "iconText": "测"}, headers=admin_headers
    )
    assert created.status_code == 200, created.text
    category_id = created.json()["data"]["id"]

    duplicated = client.post("/api/admin/categories", json={"name": name}, headers=admin_headers)
    assert duplicated.status_code == 409

    updated = client.put(
        f"/api/admin/categories/{category_id}",
        json={"name": name, "color": "c9", "enabled": False},
        headers=admin_headers,
    )
    assert updated.json()["data"]["color"] == "c9"
    assert updated.json()["data"]["enabled"] is False

    moved = client.patch(
        f"/api/admin/categories/{category_id}/move", params={"dir": -1}, headers=admin_headers
    )
    assert moved.status_code == 200

    deleted = client.delete(f"/api/admin/categories/{category_id}", headers=admin_headers)
    assert deleted.status_code == 200

    missing = client.delete(f"/api/admin/categories/{category_id}", headers=admin_headers)
    assert missing.status_code == 404


def test_product_crud(client, admin_headers):
    categories = _categories(client, admin_headers)
    category_id = categories[0]["id"]
    sku = f"TEST-{uuid.uuid4().hex[:8]}"

    payload = {
        "sku": sku,
        "name": "测试商品",
        "subtitle": "单测用",
        "brand": "拾光",
        "categoryId": category_id,
        "price": 100,
        "marketPrice": 150,
        "tags": ["新品"],
        "services": ["正品保障"],
        "description": "单测商品",
        "images": ["/images/headphone.jpg"],
        "specs": [
            {
                "name": "颜色",
                "values": [{"label": "雾黑", "delta": 0}, {"label": "白色", "delta": 20}],
            }
        ],
        "skus": [
            {"spec": {"颜色": "雾黑"}, "price": 100, "stock": 5},
            {"spec": {"颜色": "白色"}, "price": 120, "stock": 7},
        ],
    }
    created = client.post("/api/admin/products", json=payload, headers=admin_headers)
    assert created.status_code == 200, created.text
    product = created.json()["data"]
    product_id = product["id"]
    assert product["stock"] == 12
    assert float(product["price"]) == 100
    assert len(product["skus"]) == 2
    assert product["skus"][1]["spec"] == {"颜色": "白色"}
    assert product["status"]["text"] == "低库存"

    duplicated = client.post("/api/admin/products", json=payload, headers=admin_headers)
    assert duplicated.status_code == 409

    listed = client.get(
        "/api/admin/products", params={"keyword": sku}, headers=admin_headers
    ).json()["data"]
    assert listed["total"] == 1
    assert listed["summary"]["total"] >= 16

    payload["name"] = "测试商品改名"
    payload["stock"] = 99
    updated = client.put(
        f"/api/admin/products/{product_id}", json=payload, headers=admin_headers
    ).json()["data"]
    assert updated["name"] == "测试商品改名"
    assert updated["stock"] == 12

    toggled = client.patch(f"/api/admin/products/{product_id}/shelf", headers=admin_headers)
    assert toggled.json()["data"]["offShelf"] is True

    batch = client.post(
        "/api/admin/products/batch/shelf",
        json={"ids": [product_id], "offShelf": False},
        headers=admin_headers,
    )
    assert batch.json()["data"]["count"] == 1

    detail = client.get(f"/api/admin/products/{product_id}", headers=admin_headers)
    assert detail.json()["data"]["offShelf"] is False

    deleted = client.post(
        "/api/admin/products/batch/delete", json={"ids": [product_id]}, headers=admin_headers
    )
    assert deleted.json()["data"]["count"] == 1

    gone = client.get(f"/api/admin/products/{product_id}", headers=admin_headers)
    assert gone.status_code == 404


def test_admin_requires_permission(client, buyer_headers):
    resp = client.get("/api/admin/products", headers=buyer_headers)
    assert resp.status_code == 403
    assert resp.json()["message"] == "没有管理员权限"
