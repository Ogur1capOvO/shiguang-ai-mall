"""测试夹具：独立测试库（shiguang_mall_test），启动时自动建库 + 迁移 + 种子。"""

import os

os.environ["LANGFUSE_ENABLED"] = "false"
os.environ["GUIDE_VECTOR_PATH"] = ""
os.environ["GUIDE_CACHE_SECONDS"] = "0"
os.environ["AI_FALLBACK_MODEL"] = ""
os.environ["AI_REQUEST_TOKENS"] = "24000"
os.environ["AI_REQUEST_CALLS"] = "10"
os.environ["MYSQL_DB"] = "shiguang_mall_test"
os.environ.setdefault("SEED_ENABLED", "true")
# 测试会密集调用登录与下单接口，限流阈值放高，避免误伤；限流本身由专门用例覆盖
os.environ["LOGIN_LIMIT_PER_MINUTE"] = "10000"
os.environ["ORDER_LIMIT_PER_MINUTE"] = "10000"
os.environ["AI_LIMIT_PER_MINUTE"] = "10000"
# 测试不依赖 Kafka：强制关闭事件总线；发送与消费逻辑由 test_eventbus 用假 producer 覆盖
os.environ["KAFKA_BOOTSTRAP_SERVERS"] = ""

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.core.config import settings  # noqa: E402
from app.main import app  # noqa: E402

settings.ai_request_cny = None

ADMIN = {"account": "admin@shiguang.com", "password": "admin123"}
SUPER = {"account": "super@shiguang.com", "password": "super123"}
BUYER = {"account": "13800004210", "password": "123456"}


@pytest.fixture(scope="session")
def client():
    """整个测试会话共用一个应用实例（lifespan 负责建表与种子）。"""
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture(scope="session")
def admin_token(client) -> str:
    """普通管理员票据。"""
    resp = client.post("/api/auth/admin/login", json=ADMIN)
    assert resp.status_code == 200, resp.text
    return resp.json()["data"]["token"]


@pytest.fixture(scope="session")
def super_token(client) -> str:
    """超级管理员票据。"""
    resp = client.post("/api/auth/admin/login", json=SUPER)
    assert resp.status_code == 200, resp.text
    return resp.json()["data"]["token"]


@pytest.fixture(scope="session")
def buyer_token(client) -> str:
    """买家票据。"""
    resp = client.post("/api/auth/user/login", json=BUYER)
    assert resp.status_code == 200, resp.text
    return resp.json()["data"]["token"]


@pytest.fixture(scope="session")
def admin_headers(admin_token) -> dict[str, str]:
    return {"Authorization": f"Bearer {admin_token}"}


@pytest.fixture(scope="session")
def super_headers(super_token) -> dict[str, str]:
    return {"Authorization": f"Bearer {super_token}"}


@pytest.fixture(scope="session")
def buyer_headers(buyer_token) -> dict[str, str]:
    return {"Authorization": f"Bearer {buyer_token}"}
