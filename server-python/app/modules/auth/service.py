"""登录 / 注册业务逻辑：失败限流、角色分流、注册即建会员档案。"""

from datetime import datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core import revocation
from app.core.config import settings
from app.core.errors import BizError
from app.core.roles import ROLE_USER, is_admin
from app.core.security import create_token, hash_password, parse_token, verify_password
from app.db.models.account import Account, LoginLog
from app.db.models.setting import Member
from app.modules.auth.schemas import LoginRequest, RegisterRequest

BAD_CREDENTIALS = "账号或密码不正确"
STATUS_NORMAL = "正常"
STATUS_DISABLED = "已禁用"


def account_vo(account: Account) -> dict:
    """账号出参（不含密码）。"""
    return {
        "id": account.id,
        "account": account.account,
        "name": account.name,
        "role": account.role,
        "phone": account.phone,
        "status": account.status,
        "createdAt": account.created_at,
        "updatedAt": account.updated_at,
    }


def login(db: Session, request: LoginRequest, ip: str) -> dict:
    """登录：先做失败次数限流，再校验密码、状态与角色。"""
    account = request.account.strip()

    fails = _count_recent_fails(db, account)
    if fails >= settings.login_max_fails:
        raise BizError(f"登录尝试过于频繁，请 {settings.login_lock_minutes} 分钟后再试", 429)

    entity = db.scalar(select(Account).where(Account.account == account).limit(1))
    if entity is None or not verify_password(request.password, entity.password):
        _write_log(db, account, False, "账号不存在" if entity is None else "密码错误", ip)
        raise BizError(BAD_CREDENTIALS)

    if entity.status != STATUS_NORMAL:
        _write_log(db, account, False, "账号已禁用", ip)
        raise BizError("该账号已被禁用，请联系平台运维", 403)

    login_as = request.login_as or ""
    if login_as == "admin" and not is_admin(entity.role):
        _write_log(db, account, False, "非管理员账号尝试登录后台", ip)
        raise BizError("该账号不是管理员账号", 403)
    if login_as == "user" and entity.role != ROLE_USER:
        _write_log(db, account, False, "管理员账号尝试登录商城", ip)
        raise BizError("该账号不是买家账号", 403)

    _write_log(db, account, True, "登录成功", ip)
    db.commit()
    return _build_login(entity)


def register(db: Session, request: RegisterRequest, ip: str) -> dict:
    """注册买家：账号唯一，注册即建会员档案并直接登录。"""
    account = request.account.strip()
    if _exists_account(db, account):
        raise BizError("该账号已被注册", 409)
    name = request.name.strip() if request.name and request.name.strip() else account
    created = Account(
        account=account,
        password=hash_password(request.password),
        name=name,
        role=ROLE_USER,
        phone=account if account.startswith("1") and len(account) == 11 else "",
        status=STATUS_NORMAL,
    )
    db.add(created)
    db.flush()
    db.add(
        Member(
            account_id=created.id,
            level="普通会员",
            growth=0,
            collect=0,
            footprint=0,
            points=0,
            addresses=0,
        )
    )
    _write_log(db, account, True, "注册并登录", ip)
    db.commit()
    return _build_login(created)


def current(db: Session, account_id: int) -> dict:
    """当前登录账号信息。"""
    entity = db.get(Account, account_id)
    if entity is None:
        raise BizError("登录状态已失效，请重新登录", 401)
    return account_vo(entity)


def logout(authorization: str | None) -> None:
    """登出：把当前票据的 jti 写入吊销名单，未携带 jti 的老票据无法吊销。"""
    _revoke_token(authorization)


def refresh(db: Session, account_id: int, authorization: str | None) -> dict:
    """续期：吊销旧票据并签发新票据（旋转），账号不可用时拒绝。"""
    _revoke_token(authorization)
    entity = db.get(Account, account_id)
    if entity is None or entity.status != STATUS_NORMAL:
        raise BizError("登录状态已失效，请重新登录", 401)
    return _build_login(entity)


def _revoke_token(authorization: str | None) -> None:
    """按 Bearer 票据里的 jti 吊销，票据无效则静默跳过。"""
    token = authorization[7:] if authorization and authorization.startswith("Bearer ") else ""
    claims = parse_token(token) if token else None
    if not claims:
        return
    jti = claims.get("jti")
    if not isinstance(jti, str) or not jti:
        return
    exp = claims.get("exp")
    revocation.revoke(jti, float(exp) if isinstance(exp, int | float) else None)


def _build_login(entity: Account) -> dict:
    """登录成功返回：票据 + 有效期 + 账号信息。"""
    return {
        "token": create_token(entity.id, entity.account, entity.role),
        "expiresIn": settings.jwt_ttl,
        "user": account_vo(entity),
    }


def _count_recent_fails(db: Session, account: str) -> int:
    since = datetime.now() - timedelta(minutes=settings.login_lock_minutes)
    return int(
        db.scalar(
            select(func.count())
            .select_from(LoginLog)
            .where(
                LoginLog.account == account,
                LoginLog.ok.is_(False),
                LoginLog.created_at >= since,
            )
        )
        or 0
    )


def _write_log(db: Session, account: str, ok: bool, message: str, ip: str) -> None:
    """写登录日志；失败不影响登录主流程。"""
    try:
        db.add(LoginLog(account=account, ok=ok, message=message, ip=ip))
        db.flush()
    except Exception:  # noqa: BLE001 - 日志失败不阻断登录
        db.rollback()


def _exists_account(db: Session, account: str) -> bool:
    return bool(
        db.scalar(select(func.count()).select_from(Account).where(Account.account == account))
    )
