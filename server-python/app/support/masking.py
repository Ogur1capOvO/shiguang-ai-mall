"""手机号等敏感字段脱敏：日志与 AI 工具输出统一走这里。"""


def mask_phone(phone: str | None) -> str:
    """13800004210 → 138****4210；空值原样返回。"""
    value = (phone or "").strip()
    if len(value) < 7:
        return value
    return f"{value[:3]}****{value[-4:]}"
