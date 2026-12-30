"""账号管理接口（/api/admin/accounts，仅超级管理员）。"""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core import response
from app.core.deps import LoginAccount, require_super_admin
from app.db.session import get_db
from app.modules.account import service
from app.modules.account.schemas import (
    AccountCreateRequest,
    AccountStatusRequest,
    PasswordResetRequest,
    RoleUpdateRequest,
)

router = APIRouter(
    prefix="/api/admin/accounts",
    tags=["账号管理"],
    dependencies=[Depends(require_super_admin)],
)


@router.get("")
def page_accounts(
    keyword: str | None = None,
    role: str | None = None,
    page: int = Query(default=1),
    size: int = Query(default=8),
    db: Session = Depends(get_db),
):
    """账号列表（含统计）。"""
    return response.ok(service.page(db, keyword, role, page, size))


@router.post("")
def create_account(request: AccountCreateRequest, db: Session = Depends(get_db)):
    """新建账号。"""
    return response.ok(service.create(db, request), "账号创建成功")


@router.delete("/{account_id}")
def delete_account(
    account_id: int,
    login: LoginAccount = Depends(require_super_admin),
    db: Session = Depends(get_db),
):
    """删除账号。"""
    service.delete_account(db, account_id, login.id)
    return response.ok({"id": account_id}, "账号已删除")


@router.patch("/{account_id}/status")
def update_status(
    account_id: int,
    body: AccountStatusRequest | None = None,
    login: LoginAccount = Depends(require_super_admin),
    db: Session = Depends(get_db),
):
    """启用 / 停用账号。"""
    vo = service.update_status(db, account_id, body.status if body else None, login.id)
    return response.ok(vo, "账号已停用" if vo["status"] == "已禁用" else "账号已启用")


@router.patch("/{account_id}/role")
def update_role(
    account_id: int,
    request: RoleUpdateRequest,
    login: LoginAccount = Depends(require_super_admin),
    db: Session = Depends(get_db),
):
    """修改账号角色。"""
    return response.ok(service.update_role(db, account_id, request.role, login.id), "角色已更新")


@router.patch("/{account_id}/password")
def reset_password(
    account_id: int,
    request: PasswordResetRequest,
    login: LoginAccount = Depends(require_super_admin),
    db: Session = Depends(get_db),
):
    """重置账号密码，该账号所有旧会话立即失效。"""
    service.reset_password(db, account_id, request.password, login.id)
    return response.ok({"id": account_id}, "密码已重置，该账号需重新登录")
