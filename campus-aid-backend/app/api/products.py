"""
Product APIs
"""
import json
import time
import logging
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, text

from app.core.database import get_db
from app.core.deps import get_current_user
from app.models.user import User
from app.models.product import Product
from app.models.product_order import ProductOrder
from app.core.redis import get_redis
from app.ws.pubsub_router import broadcast_to_all

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/products", tags=["products"])

class ProductCreate(BaseModel):
    title: str = Field(..., max_length=100)
    description: str | None = None
    price_cent: int = Field(..., ge=0)
    category: str = Field(..., max_length=30)
    condition: str | None = Field(None, max_length=50)
    exchange_location: str | None = Field(None, max_length=200)
    images: list | dict | None = None

@router.post("", status_code=status.HTTP_201_CREATED)
async def create_product(
    req: ProductCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    product = Product(
        seller_id=current_user.id,
        title=req.title,
        description=req.description,
        price_cent=req.price_cent,
        category=req.category,
        condition=req.condition,
        exchange_location=req.exchange_location,
        images=req.images,
        status="on_sale"
    )
    db.add(product)
    await db.commit()
    await db.refresh(product)

    # 广播新商品通知，让所有在线用户的商品大厅实时刷新
    await broadcast_to_all(json.dumps({
        "type": "task_hall_update",
        "action": "new_product",
        "product_id": product.id,
    }))

    return {"id": product.id}

@router.post("/{product_id}/purchase", status_code=status.HTTP_201_CREATED)
async def purchase_product(
    product_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    redis = Depends(get_redis)
):
    # 风控：查询该 buyer_id 处于 `pending_payment` 的订单数
    risk_query = text("SELECT count(1) FROM product_orders WHERE buyer_id = :buyer_id AND status = 'pending_payment'")
    cursor = await db.execute(risk_query, {"buyer_id": current_user.id})
    pending_count = cursor.scalar()
    if pending_count >= 3:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="您有太多未支付订单，请先完成支付"
        )
        
    # 获取商品信息
    product = await db.get(Product, product_id)
    if not product or product.status != "on_sale":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="商品不存在或已被抢购"
        )
    
    # 防止自己购买自己的商品
    if product.seller_id == current_user.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="不能购买自己发布的商品"
        )
        
    # 乐观锁更新 
    update_stmt = text("""
        UPDATE products 
        SET status = 'locked', version = version + 1 
        WHERE id = :id AND version = :version AND status = 'on_sale'
    """)
    result = await db.execute(update_stmt, {"id": product_id, "version": product.version})
    
    if result.rowcount == 0:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="手慢无，商品已被抢购"
        )
        
    # 创单
    order = ProductOrder(
        product_id=product_id,
        buyer_id=current_user.id,
        amount_cent=product.price_cent,
        status="pending_payment"
    )
    db.add(order)
    await db.commit()
    await db.refresh(order)
    
    # 倒计时
    score = int(time.time()) + 900
    await redis.zadd("delayed_orders", {str(order.id): score})
    
    return {
        "order_id": order.id,
        "product_id": product_id,
        "amount_cent": order.amount_cent,
        "status": order.status
    }


@router.post("/{product_id}/off_shelf", status_code=status.HTTP_200_OK)
async def off_shelf_product(
    product_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    redis = Depends(get_redis)
):
    """卖家主动下架商品"""
    product = await db.get(Product, product_id)
    if not product:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="商品不存在")
    if product.seller_id != current_user.id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="无权操作，只有卖家可以下架自己的商品")

    if product.status == "off_shelf":
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="商品已经下架了")

    if product.status == "sold_out":
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="已卖出的商品不能下架")

    # 如果商品正被锁定（有人正在付款），需要先取消对应的待付款订单
    if product.status == "locked":
        pending_stmt = select(ProductOrder).where(
            ProductOrder.product_id == product_id,
            ProductOrder.status == "pending_payment"
        )
        pending_result = await db.execute(pending_stmt)
        pending_orders = pending_result.scalars().all()
        for order in pending_orders:
            order.status = "cancelled"
            await redis.zrem("delayed_orders", str(order.id))
        logger.info("Cancelled %d pending orders for product %d due to off_shelf", len(pending_orders), product_id)

    # 如果有已付款或发货中的订单，不允许下架（需要先完成交易）
    active_stmt = select(ProductOrder).where(
        ProductOrder.product_id == product_id,
        ProductOrder.status.in_(["paid", "delivering", "refunding"])
    )
    active_result = await db.execute(active_stmt)
    if active_result.scalars().first():
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            detail="该商品有进行中的交易（已付款/发货中/退款中），请先处理完成后再下架"
        )

    product.status = "off_shelf"
    await db.commit()
    logger.info("Product %d off-shelved by seller %d", product_id, current_user.id)

    # 广播下架通知，让所有在线用户的商品大厅实时刷新
    await broadcast_to_all(json.dumps({
        "type": "task_hall_update",
        "action": "off_shelf",
        "product_id": product_id,
    }))

    return {"message": "商品已成功下架"}

