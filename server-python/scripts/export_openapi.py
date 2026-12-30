"""导出 OpenAPI 契约：`uv run python scripts/export_openapi.py [--check]`。

CI 用 `--check` 比对 docs/openapi.json，防止接口契约被无意改动。
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.main import app  # noqa: E402

TARGET = ROOT / "docs" / "openapi.json"


def dump() -> str:
    """生成稳定的契约文本（字段排序，避免无意义 diff）。"""
    return json.dumps(app.openapi(), ensure_ascii=False, indent=2, sort_keys=True) + "\n"


def main() -> int:
    """写入契约；--check 模式下只比对，不一致返回 1。"""
    content = dump()
    if "--check" in sys.argv:
        current = TARGET.read_text(encoding="utf-8") if TARGET.exists() else ""
        if current != content:
            print("OpenAPI 契约与 docs/openapi.json 不一致，请重新执行本脚本导出")
            return 1
        print("OpenAPI 契约一致")
        return 0
    TARGET.parent.mkdir(parents=True, exist_ok=True)
    TARGET.write_text(content, encoding="utf-8")
    print(f"已导出 {TARGET}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
