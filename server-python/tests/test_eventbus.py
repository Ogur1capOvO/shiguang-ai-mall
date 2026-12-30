"""Kafka 事件总线：信封结构、失败降级、消费幂等、订单事件接入。"""

import json
import uuid
from urllib.parse import quote

import pytest
from sqlalchemy import delete

from app.core import eventbus
from app.db.models.idempotency import Idempotency
from app.db.session import SessionLocal
from app.jobs import consumer


class FakeProducer:
    """记录发送内容的假 producer，避免测试依赖真实 Broker。"""

    def __init__(self, fail: bool = False) -> None:
        self.fail = fail
        self.sent: list[dict] = []
        self.flush_count = 0

    def produce(self, topic: str, key: bytes | None = None, value: bytes | None = None) -> None:
        if self.fail:
            raise RuntimeError("broker down")
        self.sent.append(
            {
                "topic": topic,
                "key": (key or b"").decode(),
                "value": json.loads((value or b"{}").decode()),
            }
        )

    def flush(self, timeout: float | None = None) -> int:
        self.flush_count += 1
        return 0


@pytest.fixture
def fake_kafka(monkeypatch):
    """打开事件总线并注入假 producer。"""
    fake = FakeProducer()
    monkeypatch.setattr(eventbus, "_producer", fake)
    monkeypatch.setattr(eventbus.settings, "kafka_bootstrap_servers", "127.0.0.1:9092")
    yield fake


def test_publish_disabled_returns_false(monkeypatch):
    """未配置地址时静默关闭，不抛异常、不阻塞业务。"""
    monkeypatch.setattr(eventbus.settings, "kafka_bootstrap_servers", "")
    assert eventbus.enabled() is False
    assert eventbus.publish("order.created", {"orderNo": "#SG001"}, key="#SG001") is False


def test_publish_builds_envelope(fake_kafka):
    """事件带 eventId / type / occurredAt，key 为订单号。"""
    assert eventbus.publish("order.paid", {"orderNo": "#SG002"}, key="#SG002") is True
    assert len(fake_kafka.sent) == 1
    sent = fake_kafka.sent[0]
    assert sent["topic"] == eventbus.settings.kafka_topic_order_events
    assert sent["key"] == "#SG002"
    assert sent["value"]["type"] == "order.paid"
    assert len(sent["value"]["eventId"]) == 32
    assert sent["value"]["payload"]["orderNo"] == "#SG002"
    assert sent["value"]["occurredAt"]


def test_publish_swallows_broker_error(monkeypatch):
    """Broker 异常只降级为 False，绝不冒泡到下单链路。"""
    broken = FakeProducer(fail=True)
    monkeypatch.setattr(eventbus, "_producer", broken)
    monkeypatch.setattr(eventbus.settings, "kafka_bootstrap_servers", "127.0.0.1:9092")
    assert eventbus.publish("order.created", {"orderNo": "#SG003"}, key="#SG003") is False


def test_consumer_handle_is_idempotent():
    """同一 eventId 处理两次，第二次直接跳过。"""
    event = {
        "eventId": uuid.uuid4().hex,
        "type": "order.created",
        "occurredAt": "2026-12-23T10:00:00",
        "payload": {"orderNo": "#SG004"},
    }
    try:
        assert consumer.handle(event) is True
        assert consumer.handle(event) is False
    finally:
        with SessionLocal() as db:
            db.execute(
                delete(Idempotency).where(
                    Idempotency.scope == consumer.MQ_SCOPE, Idempotency.key == event["eventId"]
                )
            )
            db.commit()


def test_order_and_pay_publish_events(client, buyer_headers, monkeypatch):
    """下单发 order.created、支付发 order.paid，key 为订单号。"""
    captured: list[dict] = []

    def record(event_type, payload, key=None):
        captured.append({"type": event_type, "payload": payload, "key": key})
        return True

    monkeypatch.setattr(eventbus, "publish", record)

    for item in client.get("/api/app/cart", headers=buyer_headers).json()["data"]:
        client.delete(f"/api/app/cart/{item['id']}", headers=buyer_headers)

    product_id, spec = _first_sellable(client)
    client.post(
        "/api/app/cart",
        json={"productId": product_id, "spec": spec, "qty": 1},
        headers=buyer_headers,
    )
    created = client.post(
        "/api/app/orders",
        json={"receiverName": "林小满", "receiverPhone": "13800004210", "address": "西安市雁塔区"},
        headers=buyer_headers,
    )
    assert created.status_code == 200, created.text
    order_no = created.json()["data"]["orderNo"]

    assert captured[0]["type"] == "order.created"
    assert captured[0]["key"] == order_no
    assert captured[0]["payload"]["orderNo"] == order_no

    paid = client.post(f"/api/app/orders/{quote(order_no, safe='')}/pay", headers=buyer_headers)
    assert paid.status_code == 200, paid.text
    assert captured[-1]["type"] == "order.paid"
    assert captured[-1]["key"] == order_no


def _first_sellable(client) -> tuple[int, str]:
    """找一个有库存的商品，返回 (商品 ID, 可售规格)。"""
    products = client.get("/api/shop/products", params={"size": 5}).json()["data"]["list"]
    for item in products:
        detail = client.get(f"/api/shop/products/{item['id']}").json()["data"]["product"]
        for sku in detail["skus"]:
            if sku["stock"] and sku["enabled"]:
                return detail["id"], sku["spec"]
    raise AssertionError("没有可售商品")


def _event(payload: dict | None = None, event_type: str = "order.created") -> dict:
    return {"eventId": uuid.uuid4().hex, "type": event_type, "payload": payload or {}}


def _clean_event(event_id: str) -> None:
    with SessionLocal() as db:
        db.execute(
            delete(Idempotency).where(
                Idempotency.scope == consumer.MQ_SCOPE, Idempotency.key == event_id[:64]
            )
        )
        db.commit()


def test_consumer_retries_then_succeeds(monkeypatch):
    """前两次失败、第三次成功：事件不进入死信。"""
    event = _event({"orderNo": "#SG005"})
    calls = {"n": 0}

    def flaky(event_type: str, payload: dict) -> None:
        calls["n"] += 1
        if calls["n"] < 3:
            raise RuntimeError("下游超时")

    monkeypatch.setattr(consumer, "_dispatch", flaky)
    monkeypatch.setattr(consumer.settings, "kafka_retry_backoff_seconds", 0.0)
    try:
        assert consumer.handle(event) is True
        assert calls["n"] == 3
    finally:
        _clean_event(event["eventId"])


def test_consumer_dead_letters_after_retries(monkeypatch):
    """重试耗尽后转死信，死信带失败原因与尝试次数，且不会重复处理。"""
    event = _event({"orderNo": "#SG006"})
    sent: list[dict] = []

    def always_fail(event_type: str, payload: dict) -> None:
        raise RuntimeError("持续失败")

    def fake_send(topic: str, ev: dict, key: str | None = None, label: str = "") -> bool:
        sent.append({"topic": topic, "event": ev, "key": key})
        return True

    monkeypatch.setattr(consumer, "_dispatch", always_fail)
    monkeypatch.setattr(consumer.eventbus, "send", fake_send)
    monkeypatch.setattr(consumer.settings, "kafka_retry_backoff_seconds", 0.0)
    try:
        assert consumer.handle(event) is False
        assert len(sent) == 1
        assert sent[0]["topic"] == consumer.settings.kafka_topic_dlq
        assert sent[0]["key"] == "#SG006"
        assert sent[0]["event"]["_failure"]["reason"] == "持续失败"
        assert sent[0]["event"]["_failure"]["attempts"] == consumer.settings.kafka_max_retries + 1
        assert sent[0]["event"]["_failure"]["failedAt"]

        assert consumer.handle(event) is False
        assert len(sent) == 1
    finally:
        _clean_event(event["eventId"])


def test_dead_letter_failure_is_isolated(monkeypatch):
    """死信投递也失败时只记 critical 日志，不向上抛异常。"""
    event = _event({"orderNo": "#SG007"})

    def always_fail(event_type: str, payload: dict) -> None:
        raise RuntimeError("持续失败")

    monkeypatch.setattr(consumer, "_dispatch", always_fail)
    monkeypatch.setattr(consumer.eventbus, "send", lambda *a, **kw: False)
    monkeypatch.setattr(consumer.settings, "kafka_retry_backoff_seconds", 0.0)
    try:
        assert consumer.handle(event) is False
    finally:
        _clean_event(event["eventId"])


def test_missing_order_no_goes_dead_letter(monkeypatch):
    """脏事件（缺 orderNo）走真实分发逻辑，重试后进入死信。"""
    event = _event({})
    sent: list[dict] = []
    monkeypatch.setattr(
        consumer.eventbus,
        "send",
        lambda topic, ev, key=None, label="": sent.append(ev) or True,
    )
    monkeypatch.setattr(consumer.settings, "kafka_retry_backoff_seconds", 0.0)
    try:
        assert consumer.handle(event) is False
        assert len(sent) == 1
        assert "orderNo" in sent[0]["_failure"]["reason"]
    finally:
        _clean_event(event["eventId"])
