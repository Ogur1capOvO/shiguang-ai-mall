"""登录 / 注册模块。"""

from pydantic import Field

from app.core.schemas import CamelModel


class LoginRequest(CamelModel):
    """登录入参：loginAs 为 admin / user，服务端据此校验角色。"""

    account: str = Field(min_length=1)
    password: str = Field(min_length=1)
    login_as: str | None = None


class RegisterRequest(CamelModel):
    """买家自助注册入参。"""

    account: str = Field(pattern=r"^([^\s@]+@[^\s@]+\.[^\s@]+|1\d{10})$")
    password: str = Field(min_length=6)
    name: str | None = None
