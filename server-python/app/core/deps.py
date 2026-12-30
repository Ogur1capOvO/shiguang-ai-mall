"""请求级依赖：数据库会话、当前登录账号、管理员校验。"""

from dataclasses import dataclass

from fastapi import Depends, Header
from sqlalchemy.orm import Session

from app.core import revocation
from app.core.errors import BizError
from app.core.roles import is_admin, is_super_admin
from app.core.security import parse_token
from app.db.models.account import Account
from app.db.session import get_db

STATUS_NORMAL = "正常"


@dataclass(frozen=True)
class LoginAccount:
    """当前请求的登录账号快照。"""

    id: int
    account: str
    name: str
    role: str

    @property
    def is_admin(self) -> bool:
        return is_admin(self.role)

    @property
    def is_super_admin(self) -> bool:
        return is_super_admin(self.role)


def require_login(
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> LoginAccount:
    """解析 Authorization: Bearer <token>，并回表校验账号仍可用。"""
    token = authorization[7:] if authorization and authorization.startswith("Bearer ") else None
    claims = parse_token(token) if token else None
    if not claims:
        raise BizError("登录状态已失效，请重新登录", 401)
    jti = claims.get("jti")
    if isinstance(jti, str) and jti and revocation.is_revoked(jti):
        raise BizError("登录状态已失效，请重新登录", 401)
    try:
        account_id = int(str(claims.get("sub")))
    except (TypeError, ValueError):
        raise BizError("登录状态已失效，请重新登录", 401) from None

    account = db.get(Account, account_id)
    if account is None or account.status != STATUS_NORMAL:
        raise BizError("登录状态已失效，请重新登录", 401)
    if _issued_before_password_change(claims, account):
        raise BizError("密码已变更，请重新登录", 401)
    return LoginAccount(
        id=account.id, account=account.account, name=account.name, role=account.role
    )


def _issued_before_password_change(claims: dict[str, object], account: Account) -> bool:
    """改密后旧票据作废：票据 iat 不晚于改密时间即视为失效（无 iat 放行）。

    iat 与数据库 DateTime 都是秒级精度，因此同一秒内签发的票据也会失效，
    需要等待下一秒重新登录。
    """
    changed = account.pwd_changed_at
    if changed is None:
        return False
    issued = claims.get("iat")
    if not isinstance(issued, int | float):
        return False
    return int(issued) <= int(changed.timestamp())


def require_admin(login: LoginAccount = Depends(require_login)) -> LoginAccount:
    """管理员接口统一鉴权，业务代码不再重复判权限。"""
    if not login.is_admin:
        raise BizError("没有管理员权限", 403)
    return login


def require_super_admin(login: LoginAccount = Depends(require_login)) -> LoginAccount:
    """超级管理员专属接口：账号管理、审计日志等。"""
    if not login.is_super_admin:
        raise BizError("只有超级管理员可以执行该操作", 403)
    return login


def client_ip(x_forwarded_for: str | None, remote_addr: str | None) -> str:
    """取客户端 IP：优先 X-Forwarded-For 的第一段。"""
    if x_forwarded_for and x_forwarded_for.strip():
        return x_forwarded_for.split(",")[0].strip()
    return remote_addr or ""
