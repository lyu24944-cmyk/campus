"""
ZSET 消费者 - 15分钟未支付释放库存
"""
import asyncio
import logging
import time

from app.core.database import async_session_factory
from app.core.redis import init_redis, close_redis, get_redis_client
from app.models.product import Product
from app.models.product_order import ProductOrder

logger = logging.getLogger(__name__)

async def process_unpaid_orders():
    redis = get_redis_client()
    now = int(time.time())
    
    # 拉取超时订单
    expired_orders = await redis.zrangebyscore("delayed_orders", "-inf", now)
    
    for order_id_bytes in expired_orders:
        order_id = int(order_id_bytes)
        
        # ZREM 抢锁
        removed = await redis.zrem("delayed_orders", str(order_id))
        if removed == 0:
            continue  # 被其他 worker 抢走或已支付移除
            
        async with async_session_factory() as db:
            async with db.begin():
                order = await db.get(ProductOrder, order_id)
                if order and order.status == "pending_payment":
                    order.status = "cancelled"
                    
                    # 联动将 Product 从 locked 恢复为 on_sale
                    product = await db.get(Product, order.product_id)
                    if product and product.status == "locked":
                        product.status = "on_sale"
                        
                await db.commit()
                logger.info(f"Order {order_id} cancelled and inventory released.")

async def worker_loop():
    await init_redis()
    logger.info("Unpaid canceler worker started")
    try:
        while True:
            await process_unpaid_orders()
            await asyncio.sleep(1)
    except asyncio.CancelledError:
        logger.info("Worker stopped")
    finally:
        await close_redis()

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    asyncio.run(worker_loop())
