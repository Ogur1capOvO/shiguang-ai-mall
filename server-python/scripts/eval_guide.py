"""运行 python -m scripts.eval_guide，离线评估，不请求模型或数据库。"""

from app.modules.ai.benchmark import CASES, HOLDOUT
from app.modules.ai.guide import retrieve, search


def evaluate(cases=CASES, retriever=retrieve):
    top1 = hits = rejected = positive = 0
    rr = 0.0
    for question, expected in cases.items():
        ids = [doc["id"] for doc in retriever(question)]
        if expected:
            positive += 1
            if expected in ids:
                hits += 1
                rank = ids.index(expected) + 1
                rr += 1 / rank
                top1 += rank == 1
        elif not ids:
            rejected += 1
        if (ids[0] if ids else None) != expected:
            print(f"miss: {question} expected={expected} got={ids}")
    negative = len(cases) - positive
    print(f"Top1={top1}/{positive} Hit@3={hits}/{positive} MRR@3={rr/positive:.3f}")
    print(f"Rejected={rejected}/{negative}")
    return top1 / positive, hits / positive, rejected / negative


if __name__ == "__main__":
    print("Development")
    evaluate()
    print("Holdout")
    evaluate(HOLDOUT)

    routes = set()

    def pipeline(q):
        docs, route = search(q)
        routes.add(route)
        return docs

    print("Configured pipeline / Development")
    evaluate(CASES, pipeline)
    print("Configured pipeline / Holdout")
    evaluate(HOLDOUT, pipeline)
    print("Routes:", sorted(routes))
