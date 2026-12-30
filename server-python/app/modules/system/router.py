"""系统接口：健康检查、登录页数据卡、仪表盘、演示数据、图片上传。"""

import uuid
from datetime import datetime
from pathlib import Path

from fastapi import APIRouter, Depends, File, UploadFile
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core import response
from app.core.config import settings
from app.core.deps import require_admin
from app.core.errors import BizError
from app.db.session import get_db
from app.modules.system import service_dashboard, service_demo
from app.support.image_magic import matches_ext, sniff_image

MAX_SIZE = 5 * 1024 * 1024
ALLOWED_EXT = {"jpg", "jpeg", "png", "webp", "gif"}
CHUNK = 1024 * 1024

public_router = APIRouter(prefix="/api", tags=["系统"])
shop_router = APIRouter(prefix="/api/shop", tags=["商城"])
admin_router = APIRouter(prefix="/api/admin", tags=["后台"], dependencies=[Depends(require_admin)])


@public_router.get("/health")
def health():
    """健康检查（前端启动脚本探活用）。"""
    return response.ok({"service": "shiguang-mall-python", "time": datetime.now().isoformat()})


@public_router.get("/health/live")
def health_live():
    """存活探针：进程在即返回，不依赖外部资源。"""
    return response.ok({"status": "up"})


@public_router.get("/health/ready")
def health_ready(db: Session = Depends(get_db)):
    """就绪探针：数据库不可用时返回 503，便于负载均衡摘流量。"""
    try:
        db.execute(text("SELECT 1"))
    except SQLAlchemyError:
        raise BizError("数据库未就绪", 503) from None
    return response.ok({"status": "ready", "db": "up"})


@shop_router.get("/login-summary")
def login_summary(db: Session = Depends(get_db)):
    """商城登录页左侧经营数据卡。"""
    return response.ok(service_dashboard.login_summary(db))


@admin_router.get("/dashboard")
def dashboard(db: Session = Depends(get_db)):
    """后台仪表盘。"""
    return response.ok(service_dashboard.dashboard(db))


@admin_router.get("/demo/status")
def demo_status(db: Session = Depends(get_db)):
    """查看演示数据量。"""
    return response.ok(service_demo.status(db))


@admin_router.post("/demo/reset")
def demo_reset(db: Session = Depends(get_db)):
    """重置演示数据。"""
    return response.ok(service_demo.reset(db), "演示数据已重置（订单/购物车/优惠券）")


@admin_router.post("/upload")
async def upload_image(file: UploadFile = File(...)):
    """上传商品图片：校验后缀、真实内容（魔数）、大小，UUID 重命名防止路径遍历。"""
    original = file.filename or ""
    ext = original.rsplit(".", 1)[-1].lower() if "." in original else ""
    if ext not in ALLOWED_EXT:
        raise BizError("只支持 jpg / png / webp / gif 图片")

    head = await file.read(CHUNK)
    if not head:
        raise BizError("请选择要上传的图片")
    detected = sniff_image(head)
    if detected is None or not matches_ext(detected, ext):
        raise BizError("图片内容与后缀不一致，请上传真实的 jpg / png / webp / gif 图片")

    month = datetime.now().strftime("%Y%m")
    filename = f"{uuid.uuid4().hex}.{ext}"
    target_dir = Path(settings.upload_dir).resolve() / month
    target_dir.mkdir(parents=True, exist_ok=True)
    target = target_dir / filename

    size = len(head)
    if size > MAX_SIZE:
        raise BizError("图片不能超过 5MB")
    try:
        with target.open("wb") as handle:
            handle.write(head)
            while chunk := await file.read(CHUNK):
                size += len(chunk)
                if size > MAX_SIZE:
                    handle.close()
                    target.unlink(missing_ok=True)
                    raise BizError("图片不能超过 5MB")
                handle.write(chunk)
    except BizError:
        raise
    except OSError:
        target.unlink(missing_ok=True)
        raise BizError("图片保存失败，请重试", 500) from None

    return response.ok({"url": f"/files/{month}/{filename}", "name": original}, "上传成功")
