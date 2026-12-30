"""结构化 JSON 日志：一行一个 JSON，便于按 request-id 串联与采集。

uvicorn 的访问日志保持原样，本模块负责业务日志的格式与 request-id 注入。
"""

import json
import logging
import sys
from datetime import datetime

from app.core.trace import current_request_id

# 允许透传到日志行的业务字段
EXTRA_FIELDS = (
    "event",
    "account_id",
    "method",
    "path",
    "status",
    "cost_ms",
    "client_ip",
)


class JsonFormatter(logging.Formatter):
    """把日志记录序列化为单行 JSON，自动带上当前请求的 request_id。"""

    def format(self, record: logging.LogRecord) -> str:
        """输出固定字段 + 业务扩展字段，异常追加堆栈。"""
        payload: dict[str, object] = {
            "time": datetime.fromtimestamp(record.created).isoformat(timespec="milliseconds"),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "request_id": getattr(record, "request_id", None) or current_request_id(),
        }
        for field in EXTRA_FIELDS:
            value = getattr(record, field, None)
            if value is not None:
                payload[field] = value
        if record.exc_info:
            payload["error"] = self.formatException(record.exc_info)
        return json.dumps(payload, ensure_ascii=False, default=str)


def setup_logging(level: str = "INFO") -> None:
    """接管根日志：统一 JSON 输出，级别可配。"""
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())
    root = logging.getLogger()
    root.handlers.clear()
    root.addHandler(handler)
    root.setLevel(level.upper() or "INFO")
