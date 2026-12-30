"""AI 助手：买家只读、管理员定位、写操作草案与人工确认、过期与越权。"""

import json
from datetime import datetime, timedelta
from urllib.parse import quote

import pytest
from langchain_core.messages import AIMessage, ToolMessage
from sqlalchemy import func, select, update

from app.core.config import settings
from app.core.errors import BizError
from app.db.models.account import Account
from app.db.models.ai import AiAction
from app.db.models.catalog import Sku
from app.db.models.order import Order
from app.db.session import SessionLocal
from app.modules.ai import actions, llm, tools_admin, tools_buyer


class FakeLLM:
    """按脚本返回消息的假模型：记录绑定工具与回填消息，避免真实 API。"""

    def __init__(self, replies: list[AIMessage]) -> None:
        self.replies = list(replies)
        self.tool_names: set[str] = set()
        self.seen: list = []

    def bind_tools(self, tools) -> "FakeLLM":
        self.tool_names = {tool.name for tool in tools}
        return self

    def invoke(self, messages):
        self.seen = list(messages)
        return self.replies.pop(0)


def _enc(order_no: str) -> str:
    return quote(order_no, safe="")


def _account_id(account: str) -> int:
    with SessionLocal() as db:
        value = db.scalar(select(Account.id).where(Account.account == account))
    assert value is not None
    return value


def _clear_cart(client, headers) -> None:
    for item in client.get("/api/app/cart", headers=headers).json()["data"]:
        client.delete(f"/api/app/cart/{item['id']}", headers=headers)


def _first_sellable(client) -> tuple[int, dict]:
    products = client.get("/api/shop/products", params={"size": 8}).json()["data"]["list"]
    for item in products:
        detail = client.get(f"/api/shop/products/{item['id']}").json()["data"]["product"]
        for sku in detail["skus"]:
            if sku["stock"] and sku["stock"] > 0 and sku["enabled"]:
                return detail["id"], sku["spec"]
    raise AssertionError("没有可售商品")


def _make_order(client, headers, pay: bool = False) -> str:
    """下单（可选支付），返回订单号。"""
    _clear_cart(client, headers)
    product_id, spec = _first_sellable(client)
    client.post(
        "/api/app/cart",
        json={"productId": product_id, "spec": spec, "qty": 1},
        headers=headers,
    )
    order = client.post("/api/app/orders", json={}, headers=headers).json()["data"]
    if pay:
        client.post(f"/api/app/orders/{_enc(order['orderNo'])}/pay", headers=headers)
    return order["orderNo"]


def _first_sku_id(product_id: int) -> tuple[int, int]:
    """取该商品第一个 SKU 的 (id, 库存)，库存用例需要。"""
    with SessionLocal() as db:
        sku = db.scalar(
            select(Sku).where(Sku.product_id == product_id).order_by(Sku.id.asc()).limit(1)
        )
    assert sku is not None
    return sku.id, int(sku.stock or 0)


def test_chat_requires_key(client, buyer_headers, monkeypatch):
    """未配置密钥时明确返回 503，且不影响其他接口。"""
    monkeypatch.setattr(settings, "deepseek_api_key", "")
    resp = client.post("/api/app/ai/chat", json={"message": "你好"}, headers=buyer_headers)
    assert resp.status_code == 503
    assert "密钥" in resp.json()["message"]


def test_buyer_chat_only_binds_readonly_tools(client, buyer_headers, monkeypatch):
    """买家机器人只绑定查询工具；工具结果会回填给模型。"""
    fake = FakeLLM(
        [
            AIMessage(
                content="",
                tool_calls=[
                    {"name": "list_my_orders", "args": {}, "id": "call_1", "type": "tool_call"}
                ],
            ),
            AIMessage(content="你的订单都在这里了"),
        ]
    )
    monkeypatch.setattr(llm, "build_chat_model", lambda: fake)

    resp = client.post("/api/app/ai/chat", json={"message": "我的订单"}, headers=buyer_headers)
    assert resp.status_code == 200, resp.text
    assert resp.json()["data"]["answer"] == "你的订单都在这里了"
    assert fake.tool_names == {
        "search_products",
        "list_my_orders",
        "get_my_order",
        "consult_products",
        "consult_guide",
    }
    assert any(isinstance(message, ToolMessage) for message in fake.seen)


def test_buyer_tools_reject_other_orders():
    """买家工具即使被诱导，也只能查本人订单。"""
    buyer_id = _account_id("13800004210")
    with SessionLocal() as db:
        other = db.scalar(select(Order).where(Order.account_id != buyer_id).limit(1))
        assert other is not None, "种子数据缺少他人订单"
        with pytest.raises(BizError) as exc:
            tools_buyer.get_my_order(db, buyer_id, other.order_no)
        assert exc.value.code == 404

        found = tools_buyer.search_products(db, max_price=500, limit=3)
        assert set(found) == {"count", "products"}
        mine = tools_buyer.list_my_orders(db, buyer_id)
        assert "orders" in mine


def test_admin_read_tools_mask_phone(client, buyer_headers, admin_headers):
    """后台定位工具可查订单与会员，输出手机号脱敏。"""
    order_no = _make_order(client, buyer_headers)
    admin_id = _account_id("admin@shiguang.com")

    with SessionLocal() as db:
        orders = tools_admin.search_orders(db, keyword=order_no, date_from="2020-01-01")
        assert orders["count"] == 1
        assert "****" in orders["orders"][0]["buyerPhone"]

        buyer_id = _account_id("13800004210")
        expected = int(
            db.scalar(select(func.count()).select_from(Order).where(Order.account_id == buyer_id))
            or 0
        )
        by_phone = tools_admin.search_orders(db, phone="13800004210", limit=10)
        assert by_phone["count"] == min(expected, 10)
        # 手机号不再参与 keyword 模糊匹配，避免带出收件人为他人的订单
        assert tools_admin.search_orders(db, keyword="13800004210")["count"] == 0
        assert tools_admin.search_orders(db, phone="1380000")["count"] == 0

        products = tools_admin.search_products_admin(db, status="在售", limit=3)
        assert products["count"] >= 1

        members = tools_admin.lookup_member(db, "13800004210")
        assert members["count"] >= 1
        assert "****" in members["members"][0]["phone"]

        with pytest.raises(BizError):
            tools_admin.search_orders(db, date_from="2026/01/01")
        with pytest.raises(BizError):
            tools_admin.lookup_member(db, " ")

        with pytest.raises(BizError) as exc:
            tools_admin.propose_ship_order(db, admin_id, order_no)
        assert exc.value.code == 400


def test_admin_draft_needs_confirmation(client, buyer_headers, admin_headers, monkeypatch):
    """写操作只生成草案；确认后执行一次，重复确认被拒绝。"""
    order_no = _make_order(client, buyer_headers, pay=True)
    fake = FakeLLM(
        [
            AIMessage(
                content="",
                tool_calls=[
                    {
                        "name": "propose_ship_order",
                        "args": {"order_no": order_no},
                        "id": "call_ship",
                        "type": "tool_call",
                    }
                ],
            ),
            AIMessage(content="已生成发货草案，请确认"),
        ]
    )
    monkeypatch.setattr(llm, "build_chat_model", lambda: fake)

    resp = client.post(
        "/api/admin/ai/chat", json={"message": f"把 {order_no} 发货"}, headers=admin_headers
    )
    assert resp.status_code == 200, resp.text
    assert "admin_search_orders" in fake.tool_names and "propose_ship_order" in fake.tool_names

    tool_message = next(m for m in fake.seen if isinstance(m, ToolMessage))
    visible = json.loads(tool_message.content)
    assert visible["status"] == "pending" and "token" not in visible
    draft = resp.json()["data"]["actions"][0]
    assert draft["status"] == "pending" and draft["token"]
    assert "确认" in draft["note"]
    assert draft["token"] not in tool_message.content
    assert resp.json()["data"]["steps"][-1]["status"] == "pending"

    detail = client.get(f"/api/admin/orders/{_enc(order_no)}", headers=admin_headers)
    assert detail.json()["data"]["status"] == "待发货"

    confirmed = client.post(
        f"/api/admin/ai/actions/{draft['token']}", json={"approve": True}, headers=admin_headers
    )
    assert confirmed.status_code == 200, confirmed.text
    assert confirmed.json()["data"]["status"] == "confirmed"

    after = client.get(f"/api/admin/orders/{_enc(order_no)}", headers=admin_headers)
    assert after.json()["data"]["status"] == "已发货"

    again = client.post(
        f"/api/admin/ai/actions/{draft['token']}", json={"approve": True}, headers=admin_headers
    )
    assert again.status_code == 409


def test_admin_action_expired(client, admin_headers):
    """超过 TTL 的草案不能执行。"""
    admin_id = _account_id("admin@shiguang.com")
    with SessionLocal() as db:
        draft = actions.create(db, admin_id, "ship_order", {"order_no": "#SG-NONE"}, "过期草案")
        db.execute(
            update(AiAction)
            .where(AiAction.id == draft["id"])
            .values(expires_at=datetime.now() - timedelta(seconds=1))
        )
        db.commit()

    resp = client.post(
        f"/api/admin/ai/actions/{draft['token']}", json={"approve": True}, headers=admin_headers
    )
    assert resp.status_code == 410

    with SessionLocal() as db:
        status = db.scalar(select(AiAction.status).where(AiAction.id == draft["id"]))
    assert status == "expired"


def test_admin_action_ownership_and_cancel(client, admin_headers):
    """非发起人不能确认；发起人可取消草案且不落业务变更。"""
    admin_id = _account_id("admin@shiguang.com")
    with SessionLocal() as db:
        foreign = actions.create(
            db, admin_id + 99999, "ship_order", {"order_no": "#X"}, "他人的草案"
        )
        mine = actions.create(db, admin_id, "ship_order", {"order_no": "#X"}, "自己的草案")

    blocked = client.post(
        f"/api/admin/ai/actions/{foreign['token']}", json={"approve": True}, headers=admin_headers
    )
    assert blocked.status_code == 403

    canceled = client.post(
        f"/api/admin/ai/actions/{mine['token']}", json={"approve": False}, headers=admin_headers
    )
    assert canceled.status_code == 200
    assert canceled.json()["data"]["status"] == "cancelled"


def test_admin_stock_and_shelf_actions(client, admin_headers):
    """库存与上下架草案确认后按现有商品逻辑落库。"""
    admin_id = _account_id("admin@shiguang.com")
    product_id, _ = _first_sellable(client)
    sku_id, current_stock = _first_sku_id(product_id)
    target_stock = current_stock + 1

    with SessionLocal() as db:
        stock_draft = actions.create(
            db,
            admin_id,
            "update_stock",
            {"product_id": product_id, "stock": target_stock, "sku_id": sku_id},
            "改库存",
        )
        stock_result = actions.confirm(db, stock_draft["token"], admin_id, True)
        assert stock_result["status"] == "confirmed"

        shelf_draft = actions.create(
            db,
            admin_id,
            "update_product_status",
            {"product_id": product_id, "off_shelf": True},
            "下架",
        )
        shelf_result = actions.confirm(db, shelf_draft["token"], admin_id, True)
        assert shelf_result["status"] == "confirmed"

    detail = client.get(f"/api/admin/products/{product_id}", headers=admin_headers).json()["data"]
    assert detail["offShelf"] is True
    with SessionLocal() as db:
        sku = db.get(Sku, sku_id)
        assert sku is not None and sku.stock == target_stock

    client.post(
        "/api/admin/products/batch/shelf",
        json={"ids": [product_id], "offShelf": False},
        headers=admin_headers,
    )


def test_buyer_memory(client, buyer_headers, admin_headers, monkeypatch):
    root = "/api/app/ai"

    def send(**payload):
        return client.post(root + "/chat", headers=buyer_headers, json=payload)

    def set_pref(text):
        response = client.put(root + "/preference", headers=buyer_headers, json={"content": text})
        assert response.status_code == 200

    model = FakeLLM(
        [AIMessage(content=s) for s in ["推荐白色耳机", "这款有黑色", "临时回答", "新对话"]]
    )
    monkeypatch.setattr(llm, "build_chat_model", lambda: model)
    set_pref("预算三百元")
    first = send(message="找一副耳机", saveHistory=True)
    assert first.status_code == 200, first.text
    assert "预算三百元" in model.seen[1].content
    key = first.json()["data"]["conversationId"]
    url = f"{root}/conversations/{key}"
    second = send(message="刚才那款有黑色吗", conversationId=key, version=1)
    assert second.json()["data"]["version"] == 2
    assert [m.content for m in model.seen[-3:]] == [
        "找一副耳机",
        "推荐白色耳机",
        "刚才那款有黑色吗",
    ]
    assert send(message="旧窗口", conversationId=key, version=1).status_code == 409
    assert client.get(url, headers=admin_headers).status_code == 404
    assert client.delete(url, headers=admin_headers).status_code == 404
    assert (
        client.post(
            root + "/chat", headers=admin_headers, json={"message": "继续", "conversationId": key}
        ).status_code
        == 404
    )
    assert client.get(root + "/preference", headers=admin_headers).json()["data"]["content"] == ""
    assert len(client.get(url, headers=buyer_headers).json()["data"]["turns"]) == 2
    results = client.get(root + "/conversations", params={"keyword": "黑色"}, headers=buyer_headers)
    assert key in {item["id"] for item in results.json()["data"]["items"]}
    assert "conversationId" not in send(message="临时问题").json()["data"]
    assert len(model.seen) == 2
    new = send(message="另一会话", saveHistory=True).json()["data"]["conversationId"]
    assert len(model.seen) == 3 and "预算三百元" in model.seen[1].content
    set_pref("")
    assert client.get(root + "/preference", headers=buyer_headers).json()["data"]["content"] == ""
    assert client.delete(url, headers=buyer_headers).status_code == 200
    assert client.get(url, headers=buyer_headers).status_code == 404
    assert client.delete(root + "/conversations/" + new, headers=buyer_headers).status_code == 200


def test_context_budget():
    from app.modules.ai.memory import context

    turns = [{"question": f"问题{i}", "answer": "字" * 1000} for i in range(30)]
    history = context(turns, "")
    assert len(history) == 11
    assert "问题0" in history[0].content and "问题24" in history[0].content
    assert history[1].content == "问题25" and len(history[-1].content) == 800
