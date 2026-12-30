"""购物车与订单全链路：加购 → 下单 → 支付 → 发货 → 收货 → 再来一单 → 取消。"""

from urllib.parse import quote


def _enc(order_no: str) -> str:
    """订单号含 #，必须 URL 编码后才可放入路径。"""
    return quote(order_no, safe="")


def _clear_cart(client, headers) -> None:
    for item in client.get("/api/app/cart", headers=headers).json()["data"]:
        client.delete(f"/api/app/cart/{item['id']}", headers=headers)


def _first_sellable(client) -> tuple[int, dict, float]:
    """找一个有库存的商品，返回 (商品 ID, 可售 SKU 的规格, 价格)。"""
    products = client.get("/api/shop/products", params={"size": 5}).json()["data"]["list"]
    for item in products:
        detail = client.get(f"/api/shop/products/{item['id']}").json()["data"]["product"]
        for sku in detail["skus"]:
            if sku["stock"] and sku["stock"] > 0 and sku["enabled"]:
                return detail["id"], sku["spec"], float(sku["price"])
    raise AssertionError("没有可售商品")


def test_cart_flow(client, buyer_headers):
    _clear_cart(client, buyer_headers)
    product_id, spec, price = _first_sellable(client)

    added = client.post(
        "/api/app/cart",
        json={"productId": product_id, "spec": spec, "qty": 1},
        headers=buyer_headers,
    )
    assert added.status_code == 200, added.text
    item = added.json()["data"]
    assert item["qty"] == 1 and item["invalid"] is False
    assert item["spec"]

    again = client.post(
        "/api/app/cart",
        json={"productId": product_id, "spec": spec, "qty": 2},
        headers=buyer_headers,
    ).json()["data"]
    assert again["qty"] == 3

    patched = client.patch(
        f"/api/app/cart/{item['id']}", json={"qty": 2, "checked": True}, headers=buyer_headers
    ).json()["data"]
    assert patched["qty"] == 2

    checked = client.patch(
        "/api/app/cart/check-all", params={"checked": False}, headers=buyer_headers
    )
    assert checked.status_code == 200

    restored = client.patch(
        f"/api/app/cart/{item['id']}", json={"checked": True}, headers=buyer_headers
    ).json()["data"]
    assert restored["checked"] is True


def test_order_flow(client, buyer_headers, admin_headers):
    _clear_cart(client, buyer_headers)
    product_id, spec, _ = _first_sellable(client)
    detail = client.get(f"/api/shop/products/{product_id}").json()["data"]["product"]
    stock_before = detail["stock"]

    client.post(
        "/api/app/cart",
        json={"productId": product_id, "spec": spec, "qty": 2},
        headers=buyer_headers,
    )

    created = client.post(
        "/api/app/orders",
        json={"receiverName": "林小满", "receiverPhone": "13800004210", "address": "西安市雁塔区"},
        headers=buyer_headers,
    )
    assert created.status_code == 200, created.text
    order = created.json()["data"]
    assert order["status"] == "待付款"
    assert order["orderNo"].startswith("#SG")
    assert len(order["items"]) == 1
    assert float(order["amount"]) == round(
        float(order["itemsAmount"]) - float(order["discount"]), 2
    )

    after_stock = client.get(f"/api/shop/products/{product_id}").json()["data"]["product"]["stock"]
    assert after_stock == stock_before - 2

    empty = client.post("/api/app/orders", json={}, headers=buyer_headers)
    assert empty.status_code == 400
    assert empty.json()["message"] == "请先勾选要结算的商品"

    paid = client.post(f"/api/app/orders/{_enc(order['orderNo'])}/pay", headers=buyer_headers)
    assert paid.status_code == 200, paid.text
    assert paid.json()["data"]["status"] == "待发货"

    paid_again = client.post(f"/api/app/orders/{_enc(order['orderNo'])}/pay", headers=buyer_headers)
    assert paid_again.status_code == 400

    shipped = client.patch(
        f"/api/admin/orders/{_enc(order['orderNo'])}/ship", headers=admin_headers
    ).json()["data"]
    assert shipped["status"] == "已发货"

    received = client.post(
        f"/api/app/orders/{_enc(order['orderNo'])}/receive", headers=buyer_headers
    )
    assert received.json()["data"]["status"] == "已完成"

    reorder = client.post(
        f"/api/app/orders/{_enc(order['orderNo'])}/reorder", headers=buyer_headers
    )
    assert reorder.json()["data"]["count"] == 1

    mine = client.get("/api/app/orders", params={"status": "已完成"}, headers=buyer_headers)
    assert any(item["orderNo"] == order["orderNo"] for item in mine.json()["data"])

    admin_page = client.get("/api/admin/orders", headers=admin_headers).json()["data"]
    assert admin_page["statuses"][0] == "全部"
    assert admin_page["counts"]["全部"] >= 1

    profile = client.get("/api/app/profile", headers=buyer_headers).json()["data"]
    assert profile["user"]["account"]
    assert set(profile["counts"]) >= {"waitPay", "waitShip", "waitReceive"}


def test_cancel_order_restores_stock(client, buyer_headers):
    _clear_cart(client, buyer_headers)
    product_id, spec, _ = _first_sellable(client)
    detail = client.get(f"/api/shop/products/{product_id}").json()["data"]["product"]
    stock_before = detail["stock"]

    client.post(
        "/api/app/cart",
        json={"productId": product_id, "spec": spec, "qty": 1},
        headers=buyer_headers,
    )
    order = client.post("/api/app/orders", json={}, headers=buyer_headers).json()["data"]
    assert (
        client.get(f"/api/shop/products/{product_id}").json()["data"]["product"]["stock"]
        == stock_before - 1
    )

    canceled = client.post(
        f"/api/app/orders/{_enc(order['orderNo'])}/cancel", headers=buyer_headers
    )
    assert canceled.json()["data"]["status"] == "已取消"
    assert (
        client.get(f"/api/shop/products/{product_id}").json()["data"]["product"]["stock"]
        == stock_before
    )

    cancel_again = client.post(
        f"/api/app/orders/{_enc(order['orderNo'])}/cancel", headers=buyer_headers
    )
    assert cancel_again.status_code == 400


def test_cart_requires_login(client):
    assert client.get("/api/app/cart").status_code == 401
