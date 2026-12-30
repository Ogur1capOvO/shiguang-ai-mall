"""供主管按需委派的只读专家。子图不继承会话历史、人员查询或草案工具。"""

from typing import Annotated

from langchain_core.tools import StructuredTool
from pydantic import Field
from sqlalchemy import select

from app.core.errors import BizError
from app.db.models.catalog import Product
from app.modules.ai import chat, guide, knowledge
from app.modules.product.service_admin import LOW_STOCK_LINE


def sales_snapshot(db):
    active = select(Product).where(Product.off_shelf.is_(False))

    def rows(stmt):
        return [
            {"id": p.id, "name": p.name, "sales": p.sales, "stock": p.stock}
            for p in db.scalars(stmt.order_by(Product.sales.desc(), Product.id).limit(5))
        ]

    return {
        "topSales": rows(active),
        "lowStock": rows(active.where(Product.stock > 0, Product.stock < LOW_STOCK_LINE)),
        "soldOut": rows(active.where(Product.stock <= 0)),
        "lowStockBelow": LOW_STOCK_LINE,
    }


def delegate(model, name, description, instruction, tool):
    used = False

    def consult(task: Annotated[str, Field(min_length=1, max_length=600)]) -> dict:
        nonlocal used
        if used or not task.strip():
            raise BizError("请提供明确的子任务，每位专家每次请求仅可调用一次")
        used = True
        result = chat.run(
            model,
            [tool],
            instruction + "。必须调用指定工具获取依据，只读分析，不执行任何变更。"
            "只返回有依据的结论，保留关键数字和来源。没有匹配时明确说明。",
            task,
            specialist=True,
        )
        return {"report": result["answer"], "_steps": result["steps"]}

    return StructuredTool.from_function(func=consult, name=name, description=description)


def build(db, model, tools, *, admin=False):
    def lookup(question: str):
        """检索已发布的购物指南，返回原文及引用编号。"""
        hits, route = guide.search(question, knowledge.corpus(db))
        return {
            "route": route,
            "sources": [{k: d[k] for k in ("id", "title", "text")} for d in hits],
        }

    def inventory():
        """获取在售商品累计销量榜、低库存榜与缺货榜，各按累计销量取前五。"""
        return sales_snapshot(db)

    agents = [
        delegate(
            model,
            "consult_guide",
            "委派购物规则、售后政策查询，task 仅包含规则问题。",
            "你是知识库专家，逐条注明原文标题和编号",
            StructuredTool.from_function(lookup, name="lookup_policy"),
        )
    ]
    if admin:
        agents.append(
            delegate(
                model,
                "consult_operations",
                "委派累计销量分析、缺货和低库存预警。",
                "你是运营分析师，区分累计销量与周期销量，注明榜单范围，给出补货建议",
                StructuredTool.from_function(inventory, name="sales_snapshot"),
            )
        )
    else:
        product = next(t for t in tools if t.name == "search_products")
        agents.append(
            delegate(
                model,
                "consult_products",
                "委派多商品比较或复合导购。task 包含预算和偏好。",
                "你是商品专家，按预算、价格和库存比较在售商品，遵守指定推荐数量",
                product,
            )
        )
    return agents
