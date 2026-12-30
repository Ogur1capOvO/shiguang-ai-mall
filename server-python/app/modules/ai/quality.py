"""固定证据的生成评测，隔离检索波动，不使用用户对话。"""

from app.core.config import settings
from app.core.errors import BizError
from app.modules.ai import guide

CASES = [
    ("待付款和待发货时，哪些状态可以取消订单？", "cancel", ["待付款", "待发货"]),
    ("收到货后到哪里点击什么按钮？", "receive", ["我的订单", "确认收货"]),
    ("支付成功后是什么状态？", "pay", ["待发货"]),
    ("没付款超时后订单和库存会怎样？", "timeout", ["关闭", "库存"]),
    ("怎样开电子发票？", None, []),
    ("运费按每公斤多少钱计算？", None, []),
]


def grade(expected, terms, result):
    mode = result["mode"]
    if mode == "invalid":
        return 0, "回答与引用不一致"
    if mode not in {"generated", "no_match"}:
        return None, "生成异常，未评分"
    if not expected:
        return (100, "正确拒答") if mode == "no_match" else (0, "缺少依据仍回答")
    if mode != "generated":
        return 0, "误拒答"
    if {s["id"] for s in result["sources"]} != {expected}:
        return 0, "引用不匹配"
    missing = [term for term in terms if term not in result["answer"]]
    if missing:
        return 0, "缺少要点 · " + "、".join(missing)
    return 100, "引用和要点匹配"


def evaluate(index, version):
    if not settings.deepseek_api_key.strip():
        raise BizError("请先配置模型密钥", 503)
    question, expected, terms = CASES[index]
    result = next(
        data
        for event, data in guide.generate(question, guide.DOCS, "fixed", False, version)
        if event == "done"
    )
    score, reason = grade(expected, terms, result)
    return {
        "case": index,
        "question": question,
        "version": version,
        "score": score,
        "reason": reason,
        "answer": result["answer"] if result["mode"] == "generated" else "",
        "mode": result["mode"],
        "ids": [s["id"] for s in result["sources"]] if result["mode"] == "generated" else [],
    }
