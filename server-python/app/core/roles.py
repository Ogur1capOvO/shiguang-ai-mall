"""账号角色常量与判断，避免在业务代码里散落字符串字面量。"""

ROLE_SUPER = "super_admin"
ROLE_ADMIN = "admin"
ROLE_USER = "user"

ALL_ROLES = (ROLE_SUPER, ROLE_ADMIN, ROLE_USER)
# 可登录后台的角色：超级管理员与普通管理员
ADMIN_ROLES = (ROLE_SUPER, ROLE_ADMIN)


def is_admin(role: str | None) -> bool:
    """是否可进入后台（超管与普通管理员均可）。"""
    return role in ADMIN_ROLES


def is_super_admin(role: str | None) -> bool:
    """是否为超级管理员（账号管理、审计日志等独占能力）。"""
    return role == ROLE_SUPER
