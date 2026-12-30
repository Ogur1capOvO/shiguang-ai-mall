"""登录 / 注册 / 鉴权。"""

import uuid

ADMIN = {"account": "admin@shiguang.com", "password": "admin123"}
BUYER = {"account": "13800004210", "password": "123456"}


def test_health(client):
    resp = client.get("/api/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["code"] == 0
    assert body["data"]["service"] == "shiguang-mall-python"


def test_admin_login_ok(client):
    resp = client.post("/api/auth/admin/login", json=ADMIN)
    body = resp.json()
    assert resp.status_code == 200
    assert body["code"] == 0
    assert body["data"]["token"]
    assert body["data"]["user"]["role"] == "admin"


def test_login_wrong_password(client):
    resp = client.post(
        "/api/auth/admin/login", json={"account": ADMIN["account"], "password": "wrong-pass"}
    )
    assert resp.status_code == 400
    assert resp.json()["message"] == "账号或密码不正确"


def test_role_mismatch(client):
    resp = client.post("/api/auth/admin/login", json=BUYER)
    assert resp.status_code == 403
    assert "不是管理员账号" in resp.json()["message"]


def test_me_requires_token(client):
    resp = client.get("/api/auth/me")
    assert resp.status_code == 401
    assert resp.json()["code"] == 401


def test_me_with_token(client, buyer_headers):
    resp = client.get("/api/auth/me", headers=buyer_headers)
    assert resp.status_code == 200
    assert resp.json()["data"]["account"] == BUYER["account"]


def test_register_and_login(client):
    account = f"139{uuid.uuid4().int % 100000000:08d}"
    payload = {"account": account, "password": "abc123456", "name": "测试新人"}
    resp = client.post("/api/auth/register", json=payload)
    assert resp.status_code == 200, resp.text
    assert resp.json()["data"]["user"]["role"] == "user"

    retry = client.post("/api/auth/register", json=payload)
    assert retry.status_code == 409

    login = client.post("/api/auth/user/login", json={"account": account, "password": "abc123456"})
    assert login.status_code == 200


def test_register_invalid_account(client):
    resp = client.post("/api/auth/register", json={"account": "abc", "password": "abc123456"})
    assert resp.status_code == 400
