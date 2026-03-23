import asyncio
from app.core.database import async_session_factory
from sqlalchemy import text

async def main():
    async with async_session_factory() as db:
        # Check all products
        res = await db.execute(text("SELECT id, title, seller_id, status, price_cent FROM products ORDER BY id"))
        print("=== ALL PRODUCTS ===")
        for row in res:
            print(f"  ID={row[0]} title='{row[1]}' seller_id={row[2]} status={row[3]} price={row[4]}")
        
        # Check all orders
        res2 = await db.execute(text("SELECT id, product_id, buyer_id, status, amount_cent FROM product_orders ORDER BY id"))
        print("\n=== ALL ORDERS ===")
        for row in res2:
            print(f"  ID={row[0]} product_id={row[1]} buyer_id={row[2]} status={row[3]} amount={row[4]}")
        
        # Check all users
        res3 = await db.execute(text("SELECT id, student_id, nickname, balance_cent FROM users ORDER BY id"))
        print("\n=== ALL USERS ===")
        for row in res3:
            print(f"  ID={row[0]} student_id={row[1]} nickname='{row[2]}' balance={row[3]}")

if __name__ == "__main__":
    asyncio.run(main())
