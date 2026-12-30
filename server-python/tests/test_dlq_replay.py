"""死信重放脚本：过滤逻辑与事件重写规则。"""

from argparse import Namespace

from scripts.kafka_dlq import matches, replay


class FakeProducer:
    """记录重放投递，避免测试依赖 Broker。"""

    def __init__(self, config: dict) -> None:
        self.config = config
        self.sent: list[dict] = []

    def produce(self, topic: str, key: bytes | None = None, value: bytes | None = None) -> None:
        import json

        self.sent.append(
            {
                "topic": topic,
                "key": (key or b"").decode(),
                "event": json.loads((value or b"{}").decode()),
            }
        )

    def flush(self, timeout: float | None = None) -> int:
        return 0


def _args(event_id: str = "", order_no: str = "") -> Namespace:
    return Namespace(send=True, event_id=event_id, order_no=order_no, limit=100)


def test_matches_filters_by_event_id_and_order_no():
    event = {"eventId": "abc", "type": "order.created", "payload": {"orderNo": "#SG1"}}
    assert matches(event, _args()) is True
    assert matches(event, _args(event_id="abc")) is True
    assert matches(event, _args(event_id="other")) is False
    assert matches(event, _args(order_no="#SG1")) is True
    assert matches(event, _args(order_no="#SG2")) is False


def test_replay_assigns_new_event_id_and_keeps_origin(monkeypatch):
    """重放必须换新 eventId（否则被幂等拦下），并保留 replayedFrom 便于追溯。"""
    from scripts import kafka_dlq

    fake = FakeProducer({})
    monkeypatch.setattr(kafka_dlq, "Producer", lambda config: fake)

    dead = {
        "eventId": "old-id",
        "type": "order.paid",
        "occurredAt": "2026-12-23T15:10:00",
        "payload": {"orderNo": "#SG9", "amount": 1.0},
        "_failure": {"reason": "x", "attempts": 4},
    }
    sent = replay([("#SG9", dead)])

    assert sent == 1
    row = fake.sent[0]
    assert row["topic"] == kafka_dlq.settings.kafka_topic_order_events
    assert row["key"] == "#SG9"
    assert row["event"]["eventId"] != "old-id"
    assert row["event"]["replayedFrom"] == "old-id"
    assert row["event"]["type"] == "order.paid"
    assert row["event"]["payload"] == {"orderNo": "#SG9", "amount": 1.0}
    assert "_failure" not in row["event"]
