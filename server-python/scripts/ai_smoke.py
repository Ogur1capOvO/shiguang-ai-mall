"""AI 助手真实联调：直连本机服务，验证买家只读问答、管理员定位与写操作人工确认。

用法：uv run python scripts/ai_smoke.py [base_url]
前置：服务已在 8080 启动，.env 已配置 DEEPSEEK_API_KEY。
"""

import sys
import time
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import httpx
from sqlalchemy import select

from app.db.models.ai import AiAction
from app.db.session import SessionLocal

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8080").rstrip("/")
BUYER = {"account": "13800004210", "password": "123456"}
ADMIN = {"account": "admin@shiguang.com", "password": "admin123"}
TIMEOUT = httpx.Timeout(120.0)


def login(client: httpx.Client, path: str, body: dict[str, str]) -> dict[str, str]:
    """登录并返回鉴权头。"""
    resp = client.post(f"{BASE}{path}", json=body)
    resp.raise_for_status()
    token = resp.json()["data"]["token"]
    return {"Authorization": f"Bearer {token}"}


def ask(client: httpx.Client, path: str, headers: dict[str, str], message: str) -> str:
    """发送一句问话，返回模型回答。"""
    started = time.monotonic()
    resp = client.post(f"{BASE}{path}", json={"message": message}, headers=headers)
    elapsed = time.monotonic() - started
    print(f"\n[{path}] 用时 {elapsed:.1f}s  HTTP {resp.status_code}")
    print(f"问：{message}")
    if resp.status_code != 200:
        print(f"答：请求失败 {resp.text}")
        return ""
    answer = resp.json()["data"]["answer"]
    print(f"答：{answer}")
    return answer


def sellable(client: httpx.Client) -> tuple[int, dict[str, Any]]:
    """取第一个有货商品。"""
    data = client.get(f"{BASE}/api/shop/products", params={"size": 8}).json()["data"]["list"]
    for item in data:
        detail = client.get(f"{BASE}/api/shop/products/{item['id']}").json()["data"]["product"]
        for sku in detail["skus"]:
            if sku["enabled"] and (sku["stock"] or 0) > 0:
                return detail["id"], sku["spec"]
    raise RuntimeError("没有可售商品")


def make_unpaid_order(client: httpx.Client, headers: dict[str, str]) -> str:
    """清空购物车后下一单，供取消草案联调。"""
    for item in client.get(f"{BASE}/api/app/cart", headers=headers).json()["data"]:
        client.delete(f"{BASE}/api/app/cart/{item['id']}", headers=headers)
    product_id, spec = sellable(client)
    resp = client.post(
        f"{BASE}/api/app/cart",
        json={"productId": product_id, "spec": spec, "qty": 1},
        headers=headers,
    )
    resp.raise_for_status()
    order = client.post(f"{BASE}/api/app/orders", json={}, headers=headers)
    order.raise_for_status()
    return order.json()["data"]["orderNo"]


def latest_pending(order_no: str) -> str:
    """从库里取该订单最新待确认草案 token。"""
    with SessionLocal() as db:
        rows = list(
            db.scalars(
                select(AiAction)
                .where(AiAction.status == "pending")
                .order_by(AiAction.id.desc())
                .limit(10)
            )
        )
    for row in rows:
        if str(row.args_json.get("order_no")) == order_no:
            return row.token
    raise RuntimeError(f"未找到订单 {order_no} 的待确认草案")


def main() -> int:
    with httpx.Client(timeout=TIMEOUT) as client:
        buyer_headers = login(client, "/api/auth/user/login", BUYER)
        admin_headers = login(client, "/api/auth/admin/login", ADMIN)

        print("=" * 12, "买家只读问答", "=" * 12)
        ask(client, "/api/app/ai/chat", buyer_headers, "我的待付款订单有哪些？")
        ask(client, "/api/app/ai/chat", buyer_headers, "500 元以内的耳机推荐一下")

        print("\n" + "=" * 12, "管理员定位", "=" * 12)
        ask(
            client,
            "/api/admin/ai/chat",
            admin_headers,
            "帮我查一下手机号 13800004210 的会员信息和最近订单",
        )

        print("\n" + "=" * 12, "管理员写操作（草案 + 人工确认）", "=" * 12)
        order_no = make_unpaid_order(client, buyer_headers)
        print(f"已创建待付款订单：{order_no}")
        ask(client, "/api/admin/ai/chat", admin_headers, f"把订单 {order_no} 取消")

        token = latest_pending(order_no)
        confirmed = client.post(
            f"{BASE}/api/admin/ai/actions/{token}", json={"approve": True}, headers=admin_headers
        )
        print(f"\n确认草案 HTTP {confirmed.status_code}：{confirmed.text[:300]}")

        detail = client.get(
            f"{BASE}/api/app/orders/{order_no.replace('#', '%23')}", headers=buyer_headers
        )
        print(f"订单最终状态：{detail.json()['data']['status']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
