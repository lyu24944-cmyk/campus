import asyncio
from app.core.database import async_session_factory as SessionLocal
from sqlalchemy import text

async def main():
    async with SessionLocal() as db:
        res = await db.execute(text("SELECT buyer_id, count(1) FROM product_orders WHERE status = 'pending_payment' GROUP BY buyer_id"))
        for row in res:
            print(f"Buyer {row[0]} has {row[1]} pending orders")

if __name__ == "__main__":
    asyncio.run(main())
