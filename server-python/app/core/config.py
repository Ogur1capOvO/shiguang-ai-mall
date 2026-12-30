"""应用配置：读取 .env / 环境变量，变量名与原 Java 版 application.yml 保持一致。"""

import base64
import binascii
from functools import lru_cache
from typing import Literal
from urllib.parse import quote_plus

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """运行时配置项。"""

    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore", case_sensitive=False
    )

    app_env: str = "dev"
    server_port: int = 8080

    mysql_host: str = "127.0.0.1"
    mysql_port: int = 3306
    mysql_db: str = "shiguang_mall"
    mysql_user: str = "root"
    mysql_password: str = ""

    jwt_secret: str = ""
    jwt_ttl: int = 43200

    seed_enabled: bool = True
    upload_dir: str = "upload"
    login_max_fails: int = 5
    login_lock_minutes: int = 10
    order_pay_timeout_minutes: int = 30
    redis_url: str = ""
    cache_ttl_seconds: int = 60
    login_limit_per_minute: int = 20
    order_limit_per_minute: int = 30
    job_interval_seconds: int = 60
    log_level: str = "INFO"
    sentry_dsn: str = ""
    kafka_bootstrap_servers: str = ""
    kafka_topic_order_events: str = "mall.order.events"
    kafka_consumer_group: str = "mall-order-worker"
    kafka_topic_dlq: str = "mall.order.events.dlq"
    kafka_max_retries: int = 3
    kafka_retry_backoff_seconds: float = 1.0

    # AI 助手：密钥留空时接口返回 503，不影响其他业务
    deepseek_api_key: str = ""
    deepseek_base_url: str = "https://api.deepseek.com/v1"
    deepseek_model: str = "deepseek-chat"
    ai_fallback_model: str = ""
    ai_request_calls: int = Field(default=10, ge=1, le=32)
    ai_request_tokens: int = Field(default=24000, ge=1)
    ai_max_output_tokens: int = Field(default=1200, ge=1)
    guide_cache_seconds: int = Field(default=300, ge=0, le=3600)
    guide_hybrid: bool = True
    guide_prompt_version: Literal["v1", "v2"] = "v1"
    guide_vector_path: str = ""
    guide_min_logit: float = -1.0
    ai_input_cny_per_million: float | None = Field(default=None, ge=0, allow_inf_nan=False)
    ai_output_cny_per_million: float | None = Field(default=None, ge=0, allow_inf_nan=False)
    ai_request_cny: float | None = Field(default=None, gt=0, allow_inf_nan=False)
    langfuse_enabled: bool = False
    langfuse_public_key: str = ""
    langfuse_secret_key: str = ""
    langfuse_base_url: str = ""
    ai_max_steps: int = 4
    ai_timeout_seconds: float = 30.0
    ai_limit_per_minute: int = 20
    ai_action_ttl_seconds: int = 300

    def database_url(self, with_db: bool = True) -> str:
        """构造 SQLAlchemy 连接串；with_db=False 用于建库前的服务端连接。"""
        credential = f"{quote_plus(self.mysql_user)}:{quote_plus(self.mysql_password)}"
        base = f"mysql+pymysql://{credential}@{self.mysql_host}:{self.mysql_port}"
        if not with_db:
            return f"{base}/?charset=utf8mb4"
        return f"{base}/{self.mysql_db}?charset=utf8mb4"

    def validate(self) -> None:  # type: ignore[override]
        """启动自检：密钥与数据库口令必须显式配置，生产环境禁止再种演示数据。

        与 pydantic 的 `BaseModel.validate` 同名但语义不同（实例级 fail-fast 自检）。
        不合规直接抛 RuntimeError 终止启动，避免带病上线。
        """
        problems: list[str] = []
        if self.ai_request_cny is not None and (
            self.ai_input_cny_per_million is None or self.ai_output_cny_per_million is None
        ):
            problems.append("启用 AI_REQUEST_CNY 时必须配置输入和输出单价")
        if not self.mysql_password:
            problems.append("MYSQL_PASSWORD 未配置")
        if _secret_bytes(self.jwt_secret) is None:
            problems.append("JWT_SECRET 必须是 Base64 编码且解码后至少 32 字节")
        if self.app_env == "prod" and self.seed_enabled:
            problems.append("生产环境（APP_ENV=prod）必须设置 SEED_ENABLED=false")
        if problems:
            raise RuntimeError("配置校验失败：" + "；".join(problems))


def _secret_bytes(value: str) -> bytes | None:
    """解析 JWT 密钥：Base64 优先，不足 32 字节返回 None。"""
    if not value:
        return None
    try:
        key = base64.b64decode(value, validate=True)
    except (binascii.Error, ValueError):
        key = value.encode("utf-8")
    return key if len(key) >= 32 else None


@lru_cache
def get_settings() -> Settings:
    """单例配置，避免重复解析 .env。"""
    return Settings()


settings = get_settings()
