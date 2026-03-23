import asyncio
from app.core.database import async_session_factory
from sqlalchemy import text

async def main():
    async with async_session_factory() as db:
        await db.execute(text("UPDATE products SET status='on_sale' WHERE id=3"))
        await db.execute(text("DELETE FROM product_orders WHERE product_id=3"))
        await db.commit()
        print("Done: Product 3 reset to on_sale")

asyncio.run(main())
