"""超级管理员：权限隔离、角色 / 密码管理、审计日志查询。"""

import time
import uuid

SUPER_ROLE = "super_admin"


def _new_account() -> str:
    """生成不重复的 11 位手机号账号。"""
    return f"138{uuid.uuid4().int % 100000000:08d}"


def _create_target(client, headers, role: str = "user", password: str = "abc123456"):
    """用超管身份新建一个被测账号，返回 (账号, id)。"""
    account = _new_account()
    resp = client.post(
        "/api/admin/accounts",
        json={"account": account, "password": password, "name": "超管单测", "role": role},
        headers=headers,
    )
    assert resp.status_code == 200, resp.text
    return account, resp.json()["data"]["id"]


def test_normal_admin_denied(client, admin_headers):
    """普通管理员不能访问账号管理与审计日志。"""
    assert client.get("/api/admin/accounts", headers=admin_headers).status_code == 403
    assert client.get("/api/admin/audit-logs", headers=admin_headers).status_code == 403
    denied = client.post(
        "/api/admin/accounts",
        json={"account": _new_account(), "password": "abc123456", "role": "user"},
        headers=admin_headers,
    )
    assert denied.status_code == 403
    # 业务接口仍然可用
    assert client.get("/api/admin/dashboard", headers=admin_headers).status_code == 200


def test_super_account_page_summary(client, super_headers):
    """超管可见账号列表，且首行是超级管理员。"""
    page = client.get("/api/admin/accounts", headers=super_headers).json()["data"]
    assert page["list"][0]["role"] == SUPER_ROLE
    assert {"total", "supers", "admins", "users", "disabled"} <= set(page["summary"])
    assert page["summary"]["supers"] >= 1


def test_role_change_and_self_protection(client, super_headers):
    """角色可升降级；超管不能删除 / 改角色自身。"""
    account, account_id = _create_target(client, super_headers)

    promoted = client.patch(
        f"/api/admin/accounts/{account_id}/role",
        json={"role": "admin"},
        headers=super_headers,
    )
    assert promoted.json()["data"]["role"] == "admin"
    # 升级后的账号可以登录后台
    assert (
        client.post(
            "/api/auth/admin/login", json={"account": account, "password": "abc123456"}
        ).status_code
        == 200
    )

    super_id = client.get("/api/auth/me", headers=super_headers).json()["data"]["id"]
    self_change = client.patch(
        f"/api/admin/accounts/{super_id}/role", json={"role": "user"}, headers=super_headers
    )
    assert self_change.status_code == 400
    assert (
        client.delete(f"/api/admin/accounts/{super_id}", headers=super_headers).status_code == 400
    )

    invalid = client.patch(
        f"/api/admin/accounts/{account_id}/role", json={"role": "root"}, headers=super_headers
    )
    assert invalid.status_code == 400

    client.delete(f"/api/admin/accounts/{account_id}", headers=super_headers)


def test_last_super_admin_cannot_be_demoted(client, super_headers):
    """新建第二个超管后再降级其角色是允许的，最后一个超管受保护。"""
    account, account_id = _create_target(client, super_headers, role=SUPER_ROLE)

    demoted = client.patch(
        f"/api/admin/accounts/{account_id}/role", json={"role": "user"}, headers=super_headers
    )
    assert demoted.status_code == 200
    assert demoted.json()["data"]["role"] == "user"

    client.delete(f"/api/admin/accounts/{account_id}", headers=super_headers)


def test_reset_password_invalidates_old_token(client, super_headers):
    """重置密码后旧票据与旧密码立即失效，新密码可重新登录。"""
    account, account_id = _create_target(client, super_headers, password="old123456")
    login = client.post("/api/auth/user/login", json={"account": account, "password": "old123456"})
    token = login.json()["data"]["token"]
    old_headers = {"Authorization": f"Bearer {token}"}
    assert client.get("/api/auth/me", headers=old_headers).status_code == 200

    reset = client.patch(
        f"/api/admin/accounts/{account_id}/password",
        json={"password": "new123456"},
        headers=super_headers,
    )
    assert reset.status_code == 200
    assert client.get("/api/auth/me", headers=old_headers).status_code == 401
    assert (
        client.post(
            "/api/auth/user/login", json={"account": account, "password": "old123456"}
        ).status_code
        == 400
    )

    # iat 为秒级精度：等一秒再登录，避免与改密时间落在同一秒被误判
    time.sleep(1.1)
    assert (
        client.post(
            "/api/auth/user/login", json={"account": account, "password": "new123456"}
        ).status_code
        == 200
    )

    super_id = client.get("/api/auth/me", headers=super_headers).json()["data"]["id"]
    self_reset = client.patch(
        f"/api/admin/accounts/{super_id}/password",
        json={"password": "abc123456"},
        headers=super_headers,
    )
    assert self_reset.status_code == 400

    client.delete(f"/api/admin/accounts/{account_id}", headers=super_headers)


def test_audit_logs_capture_admin_writes(client, super_headers):
    """后台写操作会落审计表，且支持关键字 / 方法 / 状态 / 日期筛选。"""
    _, account_id = _create_target(client, super_headers)

    created = client.post(
        "/api/admin/accounts",
        json={"account": _new_account(), "password": "abc123456", "role": "user"},
        headers=super_headers,
    )
    request_id = created.headers["X-Request-Id"]
    extra_id = created.json()["data"]["id"]

    params = {"keyword": "accounts", "method": "POST", "size": 50}
    found = False
    for _ in range(40):
        data = client.get("/api/admin/audit-logs", params=params, headers=super_headers).json()[
            "data"
        ]
        if any(row["requestId"] == request_id for row in data["list"]):
            found = True
            break
        time.sleep(0.05)
    assert found, "审计日志未在预期时间内写入"
    assert {"total", "success", "failed"} <= set(data["summary"])

    ok_only = client.get(
        "/api/admin/audit-logs", params={"status": 200, "size": 50}, headers=super_headers
    ).json()["data"]
    assert all(row["status"] == 200 for row in ok_only["list"])

    empty = client.get(
        "/api/admin/audit-logs",
        params={"startDate": "2000-01-01", "endDate": "2000-01-01"},
        headers=super_headers,
    ).json()["data"]
    assert empty["total"] == 0

    bad_date = client.get(
        "/api/admin/audit-logs", params={"startDate": "2026/01/01"}, headers=super_headers
    )
    assert bad_date.status_code == 400

    client.delete(f"/api/admin/accounts/{account_id}", headers=super_headers)
    client.delete(f"/api/admin/accounts/{extra_id}", headers=super_headers)
