"""账号管理入参模型。"""

from pydantic import Field

from app.core.schemas import CamelModel

ROLE_PATTERN = r"^(super_admin|admin|user)$"


class AccountCreateRequest(CamelModel):
    """管理员新建账号入参。"""

    account: str = Field(pattern=r"^([^\s@]+@[^\s@]+\.[^\s@]+|1\d{10})$")
    password: str = Field(min_length=6)
    name: str | None = None
    role: str = Field(pattern=ROLE_PATTERN)
    phone: str | None = None


class AccountStatusRequest(CamelModel):
    """启用 / 停用入参。"""

    status: str | None = None


class RoleUpdateRequest(CamelModel):
    """修改角色入参。"""

    role: str = Field(pattern=ROLE_PATTERN)


class PasswordResetRequest(CamelModel):
    """重置密码入参。"""

    password: str = Field(min_length=6)
