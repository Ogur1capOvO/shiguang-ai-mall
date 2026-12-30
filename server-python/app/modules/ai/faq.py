"""只复用固定公共意图，不存储用户问题和请求标识。"""

import hashlib
import json
import re
from copy import deepcopy
from threading import Lock
from time import monotonic

from app.core.config import settings

ALIASES = {
    "如何取消订单": ("怎么取消订单", "订单怎么取消", "如何撤单"),
    "如何确认收货": ("怎么确认收货", "在哪里确认收货"),
    "怎么使用优惠券": ("如何使用优惠券", "优惠券怎么用"),
    "如何查看历史订单": ("历史订单在哪看", "怎么查历史订单"),
    "怎么去支付": ("如何付款", "怎么付款"),
}
INTENTS = {q: k for k, aliases in ALIASES.items() for q in (k, *aliases)}
_entries = {}
_lock = Lock()


def key(question, corpus, prompt):
    if not settings.guide_cache_seconds or not settings.deepseek_api_key.strip():
        return None
    intent = INTENTS.get(re.sub(r"[？?。！!\s]", "", question))
    if not intent:
        return None
    payload = json.dumps(
        [
            corpus,
            prompt,
            settings.deepseek_base_url,
            settings.deepseek_model,
            settings.ai_fallback_model,
        ],
        sort_keys=True,
        ensure_ascii=False,
    )
    return intent, hashlib.sha256(payload.encode()).digest()


def get(k):
    with _lock:
        entry = _entries.get(k[0])
        if entry and entry[0] == k[1] and monotonic() - entry[1] < settings.guide_cache_seconds:
            return deepcopy(entry[2])
    return None


def put(k, data):
    with _lock:
        _entries[k[0]] = (k[1], monotonic(), deepcopy(data))
