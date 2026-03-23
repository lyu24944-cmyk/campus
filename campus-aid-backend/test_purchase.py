import asyncio
from app.core.database import async_session_factory as SessionLocal
from app.models.product import Product
from app.models.product_order import ProductOrder
from app.core.redis import get_redis
from sqlalchemy import text
import time

async def main():
    async with SessionLocal() as db:
        product_id = 6
        buyer_id = 5
        
        risk_query = text("SELECT count(1) FROM product_orders WHERE buyer_id = :buyer_id AND status = 'pending_payment'")
        cursor = await db.execute(risk_query, {"buyer_id": buyer_id})
        print(f"Pending count: {cursor.scalar()}")
        
        product = await db.get(Product, product_id)
        if not product:
            print("Product not found")
            return
            
        update_stmt = text("""
            UPDATE products 
            SET status = 'locked', version = version + 1 
            WHERE id = :id AND version = :version AND status = 'on_sale'
        """)
        result = await db.execute(update_stmt, {"id": product_id, "version": product.version})
        print(f"Update rowcount: {result.rowcount}")
        
        order = ProductOrder(
            product_id=product_id,
            buyer_id=buyer_id,
            amount_cent=product.price_cent,
            status="pending_payment"
        )
        db.add(order)
        
        try:
            await db.commit()
            await db.refresh(order)
            print(f"Order created: {order.id}")
        except Exception as e:
            print(f"DB Error: {e}")
            return
            
        try:
            redis = await get_redis()
            score = int(time.time()) + 900
            await redis.zadd("delayed_orders", mapping={str(order.id): score})
            print("Added to redis!")
        except Exception as e:
            print(f"Redis Error: {e}")

if __name__ == "__main__":
    asyncio.run(main())
