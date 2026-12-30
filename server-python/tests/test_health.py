"""交付底座：健康探针与配置 fail-fast。"""

import pytest

from app.core.config import Settings


def test_health_probes(client):
    """live 只看进程，ready 探通数据库。"""
    live = client.get("/api/health/live")
    assert live.status_code == 200
    assert live.json()["data"]["status"] == "up"

    ready = client.get("/api/health/ready")
    assert ready.status_code == 200
    assert ready.json()["data"] == {"status": "ready", "db": "up"}


def test_config_validate_rejects_unsafe_prod():
    """生产环境密钥过短或仍开种子数据都必须启动失败。"""
    weak_secret = Settings(app_env="prod", seed_enabled=False, jwt_secret="short")
    with pytest.raises(RuntimeError, match="JWT_SECRET"):
        weak_secret.validate()

    prod_seed = Settings(app_env="prod", seed_enabled=True)
    with pytest.raises(RuntimeError, match="SEED_ENABLED"):
        prod_seed.validate()


def test_config_validate_accepts_dev(client):
    """开发配置校验通过。"""
    assert Settings().validate() is None
