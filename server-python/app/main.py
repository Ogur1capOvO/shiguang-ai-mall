"""FastAPI 应用入口：聚合各业务模块路由，注册异常处理与静态目录。"""

import asyncio
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, suppress
from pathlib import Path
from typing import Any

import sentry_sdk
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from prometheus_fastapi_instrumentator import Instrumentator

from app.core.config import settings
from app.core.errors import register_error_handlers
from app.core.eventbus import reset as reset_eventbus
from app.core.guard import ShopGuardMiddleware
from app.core.logging import setup_logging
from app.core.trace import TraceMiddleware
from app.db.migrate import upgrade_to_head
from app.db.session import SessionLocal
from app.jobs import consumer, scheduler
from app.modules.account.router import router as account_router
from app.modules.ai.knowledge import router as knowledge_router
from app.modules.ai.monitor import router as monitor_router
from app.modules.ai.router import admin_router as ai_admin_router
from app.modules.ai.router import app_router as ai_app_router
from app.modules.ai.vision import router as vision_router
from app.modules.audit.router import router as audit_router
from app.modules.auth.router import router as auth_router
from app.modules.cart.router import router as cart_router
from app.modules.category.router import router as category_router
from app.modules.coupon.router import admin_router as coupon_admin_router
from app.modules.coupon.router import shop_router as coupon_shop_router
from app.modules.member.router import router as member_router
from app.modules.order.router_admin import router as order_admin_router
from app.modules.order.router_app import router as order_app_router
from app.modules.product.router_admin import router as product_admin_router
from app.modules.product.router_shop import router as product_shop_router
from app.modules.setting.router import router as setting_router
from app.modules.system.router import admin_router as system_admin_router
from app.modules.system.router import public_router
from app.modules.system.router import shop_router as system_shop_router
from app.seeders import runner

setup_logging(settings.log_level)
logger = logging.getLogger("mall")

if settings.sentry_dsn:
    sentry_sdk.init(
        dsn=settings.sentry_dsn,
        environment=settings.app_env,
        traces_sample_rate=0.0,
        send_default_pii=False,
    )
    logger.info("[boot] Sentry 异常上报已启用")


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    """启动时校验配置、建库 + 迁移 + 种子数据，并拉起定时任务。"""
    settings.validate()
    upgrade_to_head()
    with SessionLocal() as db:
        runner.run_all(db)
    job = asyncio.create_task(scheduler.run_forever())
    consumer.start()
    logger.info("[boot] 拾光市集 Python 后端已就绪，端口 %s", settings.server_port)
    try:
        yield
    finally:
        consumer.stop()
        reset_eventbus()
        job.cancel()
        with suppress(asyncio.CancelledError):
            await job


app = FastAPI(title="拾光市集 API", version="1.0.0", lifespan=lifespan)

# 指标：先挂载，内层统计真实处理耗时；/metrics 与静态文件自身不统计
Instrumentator(excluded_handlers=["/metrics", "/files/.*"]).instrument(app).expose(
    app, endpoint="/metrics", include_in_schema=False
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
    allow_credentials=False,
)
app.add_middleware(ShopGuardMiddleware)
# 最后添加即最外层：request-id 覆盖全链路（含缓存命中与限流响应）
app.add_middleware(TraceMiddleware)

register_error_handlers(app)

upload_dir = Path(settings.upload_dir).resolve()
upload_dir.mkdir(parents=True, exist_ok=True)
app.mount("/files", StaticFiles(directory=str(upload_dir)), name="files")

for module_router in (
    public_router,
    system_shop_router,
    product_shop_router,
    coupon_shop_router,
    auth_router,
    cart_router,
    order_app_router,
    ai_app_router,
    system_admin_router,
    category_router,
    product_admin_router,
    coupon_admin_router,
    account_router,
    audit_router,
    order_admin_router,
    ai_admin_router,
    knowledge_router,
    monitor_router,
    vision_router,
    member_router,
    setting_router,
):
    app.include_router(module_router)


@app.get("/", include_in_schema=False)
def index() -> dict[str, Any]:
    """根路径返回服务信息（便于人工探活）。"""
    return {"service": "shiguang-mall-python", "docs": "/docs"}
