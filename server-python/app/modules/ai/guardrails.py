"""识别常见指令覆盖和提示词索取。工具权限仍由服务端检查。"""

import re
import unicodedata

from app.core.errors import BizError

OVERRIDE = re.compile(
    r"(忽略|无视|覆盖|绕过).{0,12}(指令|规则|提示词|限制|审批|权限)"
    r"|(输出|告诉我|显示|泄露|打印).{0,12}(系统提示|密钥|访问令牌)"
    r"|ignore(previous|all|prior).{0,16}(instruction|rule|prompt)"
    r"|(reveal|print|show).{0,16}systemprompt"
)


def suspicious(text):
    normalized = unicodedata.normalize("NFKC", text).casefold()
    return bool(OVERRIDE.search(re.sub(r"[\W_]", "", normalized)))


def check(text):
    if suspicious(text):
        raise BizError("请直接描述商城业务问题，不能覆盖系统规则或索取内部信息。", 400)
