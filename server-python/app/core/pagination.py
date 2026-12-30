"""分页响应：与前端约定 {list, total, page, size, pages, summary?}。"""

from collections.abc import Sequence
from math import ceil
from typing import Any


def clamp_page(page: int, size: int, max_size: int = 50) -> tuple[int, int]:
    """页码与每页条数的上下限收敛（与原 Java 版一致）。"""
    return max(1, page), min(max_size, max(1, size))


def page_payload(
    items: Sequence[Any],
    total: int,
    page: int,
    size: int,
    summary: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """组装分页结构，pages 至少为 1。"""
    payload: dict[str, Any] = {
        "list": list(items),
        "total": total,
        "page": page,
        "size": size,
        "pages": max(1, ceil(total / size)) if size else 1,
    }
    if summary is not None:
        payload["summary"] = summary
    return payload
