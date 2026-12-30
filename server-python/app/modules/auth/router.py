"""登录 / 注册接口（/api/auth）。"""

from fastapi import APIRouter, Depends, Header, Request
from sqlalchemy.orm import Session

from app.core import response
from app.core.deps import LoginAccount, client_ip, require_login
from app.db.session import get_db
from app.modules.auth import service
from app.modules.auth.schemas import LoginRequest, RegisterRequest

router = APIRouter(prefix="/api/auth", tags=["登录"])


def _ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for")
    remote = request.client.host if request.client else None
    return client_ip(forwarded, remote)


@router.post("/admin/login")
def admin_login(request: LoginRequest, http_request: Request, db: Session = Depends(get_db)):
    """后台管理端登录。"""
    request.login_as = "admin"
    return response.ok(service.login(db, request, _ip(http_request)))


@router.post("/user/login")
def user_login(request: LoginRequest, http_request: Request, db: Session = Depends(get_db)):
    """商城买家登录。"""
    request.login_as = "user"
    return response.ok(service.login(db, request, _ip(http_request)))


@router.post("/login")
def login(request: LoginRequest, http_request: Request, db: Session = Depends(get_db)):
    """兼容入口，角色由 loginAs 决定。"""
    return response.ok(service.login(db, request, _ip(http_request)))


@router.post("/register")
def register(request: RegisterRequest, http_request: Request, db: Session = Depends(get_db)):
    """买家注册。"""
    return response.ok(service.register(db, request, _ip(http_request)), "注册成功")


@router.get("/me")
def me(login: LoginAccount = Depends(require_login), db: Session = Depends(get_db)):
    """当前登录账号。"""
    return response.ok(service.current(db, login.id))


@router.post("/logout")
def logout(
    login: LoginAccount = Depends(require_login),
    authorization: str | None = Header(default=None),
):
    """登出：吊销当前票据，之后再用该票据访问一律 401。"""
    service.logout(authorization)
    return response.ok(None, "已退出登录")


@router.post("/refresh")
def refresh(
    login: LoginAccount = Depends(require_login),
    db: Session = Depends(get_db),
    authorization: str | None = Header(default=None),
):
    """续期：旧票据立即失效，换发新票据（前端替换本地 token 即可）。"""
    return response.ok(service.refresh(db, login.id, authorization), "续期成功")
