"""本地 stdio 服务，仅暴露公开商品与已发布购物指南。"""

from typing import Annotated, Any

from fastapi.encoders import jsonable_encoder
from mcp.server.fastmcp import FastMCP
from pydantic import Field

from app.db.session import SessionLocal
from app.modules.ai import guide, knowledge, tools_buyer

server = FastMCP("shiguang-mall")


@server.tool()
def search_products(
    keyword: Annotated[str, Field(max_length=80)] = "",
    min_price: Annotated[float | None, Field(ge=0, le=1e9)] = None,
    max_price: Annotated[float | None, Field(ge=0, le=1e9)] = None,
    limit: Annotated[int, Field(ge=1, le=10)] = 5,
) -> dict[str, Any]:
    """按关键词和人民币价格区间查询在售且有库存的商品。"""
    if min_price is not None and max_price is not None and min_price > max_price:
        raise ValueError("最低价不能高于最高价")
    with SessionLocal() as db:
        return jsonable_encoder(
            tools_buyer.search_products(db, keyword, min_price, max_price, limit)
        )


@server.tool()
def search_guide(question: Annotated[str, Field(min_length=1, max_length=300)]) -> dict[str, Any]:
    """检索已发布的购物规则，返回可引用的原文。无结果时请勿推测。"""
    if not question.strip():
        raise ValueError("问题不能为空")
    with SessionLocal() as db:
        docs = knowledge.corpus(db)
    hits, route = guide.search(question, docs)
    return {
        "retrieval": route,
        "sources": [{k: doc[k] for k in ("id", "title", "text", "path")} for doc in hits],
    }


if __name__ == "__main__":
    server.run(transport="stdio")
