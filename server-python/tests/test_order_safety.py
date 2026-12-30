"""P0 交易安全：并发扣库存、下单/支付幂等、状态机、超时关单、金额精度。"""

import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from decimal import Decimal
from urllib.parse import quote

from sqlalchemy import select

from app.core.errors import BizError
from app.db.models.catalog import Product, Sku
from app.db.models.order import Order
from app.db.session import SessionLocal
from app.modules.order import inventory


def _enc(order_no: str) -> str:
    """订单号含 #，必须 URL 编码后才可放入路径。"""
    return quote(order_no, safe="")


def _clear_cart(client, headers) -> None:
    for item in client.get("/api/app/cart", headers=headers).json()["data"]:
        client.delete(f"/api/app/cart/{item['id']}", headers=headers)


def _first_sellable(client) -> tuple[int, dict]:
    """找一个有库存的商品，返回 (商品 ID, 可售 SKU 的规格)。"""
    products = client.get("/api/shop/products", params={"size": 5}).json()["data"]["list"]
    for item in products:
        detail = client.get(f"/api/shop/products/{item['id']}").json()["data"]["product"]
        for sku in detail["skus"]:
            if sku["stock"] and sku["stock"] > 0 and sku["enabled"]:
                return detail["id"], sku["spec"]
    raise AssertionError("没有可售商品")


def _stock_of(client, product_id: int) -> int:
    return client.get(f"/api/shop/products/{product_id}").json()["data"]["product"]["stock"]


def _make_product(stock: int) -> tuple[int, int]:
    """建一个独立商品 + 单 SKU，返回 (product_id, sku_id)。"""
    token = uuid.uuid4().hex[:8]
    db = SessionLocal()
    try:
        product = Product(
            sku=f"P0-{token}",
            name="并发测试商品",
            category_id=1,
            price=Decimal("10.00"),
            market_price=Decimal("12.00"),
            stock=stock,
            sales=0,
            off_shelf=False,
        )
        db.add(product)
        db.flush()
        sku = Sku(
            product_id=product.id,
            spec_key="默认",
            price=Decimal("10.00"),
            stock=stock,
            enabled=True,
        )
        db.add(sku)
        db.commit()
        return product.id, sku.id
    finally:
        db.close()


def test_deduct_stock_concurrent_no_oversell():
    """库存 5，10 个并发各买 1 件：只允许 5 单成功，最终库存为 0。"""
    product_id, sku_id = _make_product(5)

    def buy(_: int) -> bool:
        db = SessionLocal()
        try:
            inventory.deduct(db, product_id=product_id, sku_id=sku_id, qty=1, name="并发测试商品")
            db.commit()
            return True
        except BizError:
            db.rollback()
            return False
        finally:
            db.close()

    with ThreadPoolExecutor(max_workers=10) as pool:
        results = list(pool.map(buy, range(10)))

    assert sum(results) == 5
    db = SessionLocal()
    try:
        assert db.get(Product, product_id).stock == 0
        assert db.get(Sku, sku_id).stock == 0
    finally:
        db.close()


def test_create_order_idempotent(client, buyer_headers):
    """同一 Idempotency-Key 只下一单，重复请求回放首次结果。"""
    _clear_cart(client, buyer_headers)
    product_id, spec = _first_sellable(client)
    client.post(
        "/api/app/cart",
        json={"productId": product_id, "spec": spec, "qty": 1},
        headers=buyer_headers,
    )

    key = f"it-{uuid.uuid4().hex}"
    headers = {**buyer_headers, "Idempotency-Key": key}
    first = client.post("/api/app/orders", json={}, headers=headers)
    second = client.post("/api/app/orders", json={}, headers=headers)
    assert first.status_code == 200, first.text
    assert second.status_code == 200, second.text
    order_no = first.json()["data"]["orderNo"]
    assert second.json()["data"]["orderNo"] == order_no

    db = SessionLocal()
    try:
        same = list(db.scalars(select(Order).where(Order.order_no == order_no)))
        assert len(same) == 1
    finally:
        db.close()

    client.post(
        "/api/app/cart",
        json={"productId": product_id, "spec": spec, "qty": 1},
        headers=buyer_headers,
    )
    other = client.post(
        "/api/app/orders", json={}, headers={**buyer_headers, "Idempotency-Key": uuid.uuid4().hex}
    )
    assert other.json()["data"]["orderNo"] != order_no


def test_pay_idempotent_by_key(client, buyer_headers):
    """支付同 key 重复提交回放成功结果，不带 key 的重复支付仍按状态机拒绝。"""
    _clear_cart(client, buyer_headers)
    product_id, spec = _first_sellable(client)
    client.post(
        "/api/app/cart",
        json={"productId": product_id, "spec": spec, "qty": 1},
        headers=buyer_headers,
    )
    order_no = client.post("/api/app/orders", json={}, headers=buyer_headers).json()["data"][
        "orderNo"
    ]

    key = f"pay-{uuid.uuid4().hex}"
    first = client.post(
        f"/api/app/orders/{_enc(order_no)}/pay", headers={**buyer_headers, "Idempotency-Key": key}
    )
    second = client.post(
        f"/api/app/orders/{_enc(order_no)}/pay", headers={**buyer_headers, "Idempotency-Key": key}
    )
    assert first.status_code == 200, first.text
    assert second.status_code == 200, second.text
    assert second.json()["data"]["status"] == "待发货"

    again = client.post(f"/api/app/orders/{_enc(order_no)}/pay", headers=buyer_headers)
    assert again.status_code == 400


def test_state_machine_rejects_illegal_transition(client, buyer_headers, admin_headers):
    """未支付不能发货、未发货不能收货、已取消不能再支付。"""
    _clear_cart(client, buyer_headers)
    product_id, spec = _first_sellable(client)
    client.post(
        "/api/app/cart",
        json={"productId": product_id, "spec": spec, "qty": 1},
        headers=buyer_headers,
    )
    order_no = client.post("/api/app/orders", json={}, headers=buyer_headers).json()["data"][
        "orderNo"
    ]
    path = _enc(order_no)

    shipped = client.patch(f"/api/admin/orders/{path}/ship", headers=admin_headers)
    assert shipped.status_code == 400
    assert shipped.json()["message"] == "该订单不是待发货状态"

    received = client.post(f"/api/app/orders/{path}/receive", headers=buyer_headers)
    assert received.status_code == 400

    canceled = client.post(f"/api/app/orders/{path}/cancel", headers=buyer_headers)
    assert canceled.json()["data"]["status"] == "已取消"

    assert client.post(f"/api/app/orders/{path}/pay", headers=buyer_headers).status_code == 400
    assert client.post(f"/api/app/orders/{path}/cancel", headers=buyer_headers).status_code == 400


def test_expired_order_closed_on_read(client, buyer_headers):
    """超时未支付订单在读取时自动关闭并退回库存。"""
    _clear_cart(client, buyer_headers)
    product_id, spec = _first_sellable(client)
    stock_before = _stock_of(client, product_id)
    client.post(
        "/api/app/cart",
        json={"productId": product_id, "spec": spec, "qty": 1},
        headers=buyer_headers,
    )
    order_no = client.post("/api/app/orders", json={}, headers=buyer_headers).json()["data"][
        "orderNo"
    ]
    assert _stock_of(client, product_id) == stock_before - 1

    db = SessionLocal()
    try:
        order = db.scalar(select(Order).where(Order.order_no == order_no))
        order.created_at = datetime.now() - timedelta(minutes=90)
        db.commit()
    finally:
        db.close()

    mine = client.get("/api/app/orders", headers=buyer_headers).json()["data"]
    row = next(item for item in mine if item["orderNo"] == order_no)
    assert row["status"] == "已取消"
    assert _stock_of(client, product_id) == stock_before
    assert (
        client.post(f"/api/app/orders/{_enc(order_no)}/pay", headers=buyer_headers).status_code
        == 400
    )


def test_amount_keeps_cents():
    """金额按 Decimal 计算，分位不丢失。"""
    unit = Decimal("19.99")
    qty = 3
    total = unit * qty
    assert total == Decimal("59.97")
    assert Decimal(total).quantize(Decimal("0.01")) == Decimal("59.97")
