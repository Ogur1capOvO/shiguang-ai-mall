"""买家购物车接口（/api/app/cart，需要登录）。"""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core import response
from app.core.deps import LoginAccount, require_login
from app.db.session import get_db
from app.modules.cart import service
from app.modules.cart.schemas import CartAddRequest, CartMergeRequest, CartUpdateRequest

router = APIRouter(prefix="/api/app/cart", tags=["购物车"])


@router.get("")
def list_cart(login: LoginAccount = Depends(require_login), db: Session = Depends(get_db)):
    """购物车列表。"""
    return response.ok(service.list_items(db, login.id))


@router.post("")
def add_cart(
    request: CartAddRequest,
    login: LoginAccount = Depends(require_login),
    db: Session = Depends(get_db),
):
    """加入购物车。"""
    return response.ok(service.add(db, login.id, request), "已加入购物车")


@router.patch("/check-all")
def check_all(
    checked: bool,
    login: LoginAccount = Depends(require_login),
    db: Session = Depends(get_db),
):
    """全选 / 全不选。"""
    return response.ok({"count": service.check_all(db, login.id, checked)})


@router.post("/merge")
def merge_cart(
    request: CartMergeRequest,
    login: LoginAccount = Depends(require_login),
    db: Session = Depends(get_db),
):
    """合并未登录时的本地购物车。"""
    return response.ok({"merged": service.merge(db, login.id, request)})


@router.patch("/{item_id}")
def update_cart(
    item_id: int,
    request: CartUpdateRequest,
    login: LoginAccount = Depends(require_login),
    db: Session = Depends(get_db),
):
    """修改数量 / 勾选。"""
    return response.ok(service.update(db, login.id, item_id, request.qty, request.checked))


@router.delete("/{item_id}")
def remove_cart(
    item_id: int,
    login: LoginAccount = Depends(require_login),
    db: Session = Depends(get_db),
):
    """移除单个商品。"""
    service.remove(db, login.id, item_id)
    return response.ok(None, "已从购物车移除")


@router.delete("")
def remove_checked(login: LoginAccount = Depends(require_login), db: Session = Depends(get_db)):
    """删除已勾选商品。"""
    count = service.remove_checked(db, login.id)
    return response.ok({"count": count}, f"已删除 {count} 件商品")
