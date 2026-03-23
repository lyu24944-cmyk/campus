"""
二手大厅 API — GET /api/products
高性能搜索：keyword 参数命中 pg_trgm GIN 索引。
索引表达式：(coalesce(title, '') || ' ' || coalesce(description, ''))
"""

import logging
from datetime import datetime

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.models.product import Product

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/products", tags=["products"])


# ══════════════════════════════════════════════
#  响应 Schema
# ══════════════════════════════════════════════


class ProductListItem(BaseModel):
    """商品列表单项（不暴露 version 等内部字段）。"""

    id: int
    seller_id: int
    category: str
    title: str
    description: str | None = None
    price_cent: int
    images: list | dict | None = None
    condition: str | None = None
    exchange_location: str | None = None
    status: str
    created_at: datetime

    model_config = {"from_attributes": True}


class ProductListResponse(BaseModel):
    """分页列表响应。"""

    total: int = Field(..., description="符合条件的总记录数")
    page: int
    page_size: int
    items: list[ProductListItem]


# ══════════════════════════════════════════════
#  辅助：构造与 GIN 索引精确匹配的搜索表达式
# ══════════════════════════════════════════════


def _search_expression():
    """
    返回与 DDL 中 GIN 索引完全一致的 SQL 表达式：
      coalesce(title, '') || ' ' || coalesce(description, '')
    必须精确匹配，PG 才会走索引。
    """
    return (
        func.coalesce(Product.title, "")
        .concat(" ")
        .concat(func.coalesce(Product.description, ""))
    )


# ══════════════════════════════════════════════
#  GET /api/products — 二手大厅检索
# ══════════════════════════════════════════════


@router.get("/{product_id}", response_model=ProductListItem, summary="获取单个商品详情")
async def get_product(
    product_id: int,
    db: AsyncSession = Depends(get_db)
):
    """获取指定ID的商品详细信息"""
    product = await db.get(Product, product_id)
    if not product:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="商品不存在或已下架")
    return ProductListItem.model_validate(product)

@router.get(
    "",
    response_model=ProductListResponse,
    summary="二手商城 — 分页列表 + 关键词检索",
)
async def list_products(
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(20, ge=1, le=100, description="每页条数"),
    status: str = Query("on_sale", description="商品状态过滤"),
    keyword: str | None = Query(None, description="搜索关键词（命中 pg_trgm GIN 索引）"),
    db: AsyncSession = Depends(get_db),
) -> ProductListResponse:
    """
    分页查询商品列表。

    - **status**：默认只查 on_sale（在售）的商品。
    - **keyword**：使用 pg_trgm ILIKE 搜索 title + description 合并文本，
      走 GIN 索引，中文友好。
    """
    # ── 基础 WHERE 条件 ──
    conditions = [Product.status == status]

    if keyword:
        # ⚠️ 表达式必须和 GIN 索引定义精确对齐，否则 PG 不走索引
        search_expr = _search_expression()
        conditions.append(search_expr.ilike(f"%{keyword}%"))

    where_clause = select(Product).where(*conditions)

    # ── 1. COUNT 查询（独立一次 round-trip）──
    count_stmt = select(func.count()).select_from(where_clause.subquery())
    total: int = (await db.execute(count_stmt)).scalar_one()

    # ── 2. 分页列表查询 ──
    list_stmt = (
        where_clause
        .order_by(Product.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    result = await db.execute(list_stmt)
    products = result.scalars().all()

    return ProductListResponse(
        total=total,
        page=page,
        page_size=page_size,
        items=[ProductListItem.model_validate(p) for p in products],
    )
