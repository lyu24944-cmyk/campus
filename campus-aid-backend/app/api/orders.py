"""
Orders API
支付、发货、确认收货、退款
"""
import json
import time
import logging
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, or_

from app.core.database import get_db
from app.core.deps import get_current_user
from app.models.user import User
from app.models.product import Product
from app.models.product_order import ProductOrder
from app.models.wallet_flow import WalletFlow
from app.core.redis import get_redis
from app.ws.pubsub_router import broadcast_to_user

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/orders", tags=["orders"])


class OrderListItem(BaseModel):
    id: int
    product_id: int
    buyer_id: int
    amount_cent: int
    status: str
    created_at: datetime
    product_title: str
    product_image: str | None = None
    seller_id: int

class OrderListResponse(BaseModel):
    orders: list[OrderListItem]

@router.get("", response_model=OrderListResponse)
async def list_orders(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """查询当前用户作为买家或卖家的所有订单，并携带商品元数据"""
    stmt = (
        select(ProductOrder, Product)
        .join(Product, ProductOrder.product_id == Product.id)
        .where(
            or_(
                ProductOrder.buyer_id == current_user.id,
                Product.seller_id == current_user.id
            )
        )
        .order_by(ProductOrder.created_at.desc())
    )
    result = await db.execute(stmt)
    rows = result.all()
    
    orders = []
    for order, product in rows:
        img = None
        if product.images and isinstance(product.images, list) and len(product.images) > 0:
            img = str(product.images[0])
            
        orders.append({
            "id": order.id,
            "product_id": order.product_id,
            "buyer_id": order.buyer_id,
            "amount_cent": order.amount_cent,
            "status": order.status,
            "created_at": order.created_at,
            "product_title": product.title,
            "product_image": img,
            "seller_id": product.seller_id
        })
    return {"orders": orders}

@router.post("/{order_id}/cancel", status_code=status.HTTP_200_OK)
async def cancel_order(
    order_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    redis = Depends(get_redis)
):
    """买家主动取消待支付订单"""
    order = await db.get(ProductOrder, order_id)
    if not order or order.buyer_id != current_user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="订单不存在")
    if order.status != "pending_payment":
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="非待支付状态，无法取消")
        
    order.status = "cancelled"
    # 解锁商品库存
    product = await db.get(Product, order.product_id)
    if product and product.status == "locked":
        product.status = "on_sale"
    
    await db.commit()
    
    # 移除定时取消的 Redis 降级任务
    await redis.zrem("delayed_orders", str(order.id))

    # 通知卖家：买家取消了订单
    if product:
        await broadcast_to_user(product.seller_id, json.dumps({
            "type": "order_cancelled",
            "order_id": order.id,
        }))

    return {"message": "订单已主动取消"}

@router.post("/{order_id}/pay", status_code=status.HTTP_200_OK)
async def pay_order(
    order_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    redis = Depends(get_redis)
):
    """模拟支付"""
    order = await db.get(ProductOrder, order_id)
    if not order or order.buyer_id != current_user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="订单不存在")
    if order.status != "pending_payment":
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="非待支付状态")
        
    order.status = "paid"
    product = await db.get(Product, order.product_id)
    if product:
        product.status = "sold_out"
    
    await db.commit()
    
    # 防止误取消
    await redis.zrem("delayed_orders", str(order.id))
    logger.info(f"Order {order.id} paid successfully.")

    # 通知卖家：买家已付款，请尽快发货
    if product:
        await broadcast_to_user(product.seller_id, json.dumps({
            "type": "order_paid",
            "order_id": order.id,
        }))

    return {"message": "支付成功"}


@router.post("/{order_id}/deliver", status_code=status.HTTP_200_OK)
async def deliver_order(
    order_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    redis = Depends(get_redis)
):
    """卖家发货"""
    order = await db.get(ProductOrder, order_id)
    if not order:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="订单不存在")
    product = await db.get(Product, order.product_id)
    if not product or product.seller_id != current_user.id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="无权操作")
        
    if order.status != "paid":
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="订单未支付或已发货")
        
    order.status = "delivering"
    await db.commit()
    
    # 7天防装死不收货的自动确认 ZSET
    score = int(time.time()) + 7 * 86400
    await redis.zadd("auto_confirm_orders", {str(order.id): score})

    # 通知买家：卖家已发货，刷新订单状态
    await broadcast_to_user(order.buyer_id, json.dumps({
        "type": "order_delivered",
        "order_id": order.id,
    }))

    return {"message": "发货成功"}


@router.post("/{order_id}/confirm", status_code=status.HTTP_200_OK)
async def confirm_order(
    order_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    redis = Depends(get_redis)
):
    """买家确认收货"""
    order = await db.get(ProductOrder, order_id)
    if not order or order.buyer_id != current_user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="订单不存在")
    if order.status != "delivering":
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="未发货或已结束")
        
    product = await db.get(Product, order.product_id)
    seller = await db.get(User, product.seller_id)
    
    order.status = "completed"
    seller.balance_cent += order.amount_cent
    
    wallet_flow = WalletFlow(
        user_id=seller.id,
        amount_cent=order.amount_cent,
        flow_type="income",
        order_id=order.id
    )
    db.add(wallet_flow)
    await db.commit()
    
    # 移除自动确认 ZSET
    await redis.zrem("auto_confirm_orders", str(order.id))

    # 通知卖家：买家已确认收货，佣金已到账
    await broadcast_to_user(product.seller_id, json.dumps({
        "type": "order_completed",
        "order_id": order.id,
    }))

    return {"message": "收货确认，资金已打入卖家钱包"}


@router.post("/{order_id}/refund", status_code=status.HTTP_200_OK)
async def request_refund(
    order_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """买家拒收申请退款"""
    order = await db.get(ProductOrder, order_id)
    if not order or order.buyer_id != current_user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="订单不存在")
    if order.status != "delivering":
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="不在待收货状态，无法退款")
        
    order.status = "refunding"
    product = await db.get(Product, order.product_id)
    await db.commit()

    # 通知卖家：买家申请了退款
    if product:
        await broadcast_to_user(product.seller_id, json.dumps({
            "type": "order_refunding",
            "order_id": order.id,
        }))

    return {"message": "退款申请已提交"}


@router.post("/{order_id}/agree_refund", status_code=status.HTTP_200_OK)
async def agree_refund(
    order_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    redis = Depends(get_redis)
):
    """卖家同意退款（面交拒收）"""
    order = await db.get(ProductOrder, order_id)
    if not order:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="订单不存在")
        
    product = await db.get(Product, order.product_id)
    if not product or product.seller_id != current_user.id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="无权操作")
        
    if order.status != "refunding":
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="该订单未申请退款")
        
    order.status = "refunded"
    product.status = "on_sale"  # 退回后重新售卖
    
    await db.commit()
    
    # 移除自动确认倒计时
    await redis.zrem("auto_confirm_orders", str(order.id))

    # 通知买家：卖家已同意退款
    await broadcast_to_user(order.buyer_id, json.dumps({
        "type": "order_refunded",
        "order_id": order.id,
    }))

    return {"message": "已同意退款，商品状态恢复上架"}
