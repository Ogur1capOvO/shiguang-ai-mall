"""轻量压测基线：首页 / 商品列表 / 筛选项三条读链路。

用法（在 server-python 目录执行，复用后端虚拟环境）：
    uv run python ../scripts/loadtest.py [base_url] [并发数] [总轮次]
默认 http://127.0.0.1:8080，20 并发 × 200 轮（每轮三条链路各请求一次）。
"""

import statistics
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import httpx

BASE_URL = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8080"
WORKERS = int(sys.argv[2]) if len(sys.argv) > 2 else 20
ROUNDS = int(sys.argv[3]) if len(sys.argv) > 3 else 200
PATHS = ("/api/shop/home", "/api/shop/products?size=8", "/api/shop/filters")

_local = threading.local()


def _client() -> httpx.Client:
    """每个线程复用一个连接池，避免建立连接的开销污染基线。"""
    client = getattr(_local, "client", None)
    if client is None:
        client = httpx.Client(base_url=BASE_URL, timeout=10)
        _local.client = client
    return client


def run_round(_: int) -> tuple[list[float], int]:
    """跑一轮（三条链路各请求一次），返回耗时与错误数。"""
    latencies: list[float] = []
    errors = 0
    client = _client()
    for path in PATHS:
        start = time.perf_counter()
        try:
            resp = client.get(path)
            if resp.status_code >= 400:
                errors += 1
        except httpx.HTTPError:
            errors += 1
        latencies.append((time.perf_counter() - start) * 1000)
    return latencies, errors


def main() -> None:
    """执行压测并打印基线指标。"""
    started = time.perf_counter()
    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        results = list(pool.map(run_round, range(ROUNDS)))
    elapsed = time.perf_counter() - started

    latencies = sorted(item for group, _ in results for item in group)
    errors = sum(count for _, count in results)
    total = len(latencies)
    p95 = statistics.quantiles(latencies, n=20)[18] if total >= 20 else latencies[-1]

    print(f"目标        : {BASE_URL}")
    print(f"并发 / 轮次 : {WORKERS} / {ROUNDS}")
    print(f"总请求      : {total}，耗时 {elapsed:.2f}s")
    print(f"QPS         : {total / elapsed:.1f}")
    print(f"延迟        : P50 {statistics.median(latencies):.1f}ms，P95 {p95:.1f}ms，"
          f"MAX {latencies[-1]:.1f}ms")
    print(f"错误率      : {errors / total:.2%}")


if __name__ == "__main__":
    main()
