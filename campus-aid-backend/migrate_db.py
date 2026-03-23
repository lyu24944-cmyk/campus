import asyncio
from sqlalchemy.ext.asyncio import create_async_engine

async def run():
    engine = create_async_engine("postgresql+asyncpg://postgres:postgres@localhost:5432/campus_aid")
    async with engine.begin() as conn:
        import app.models
        from app.models.base import Base
        await conn.run_sync(Base.metadata.create_all)
        
        from sqlalchemy import text
        # safely add balance_cent column
        await conn.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS balance_cent INTEGER NOT NULL DEFAULT 0;"))
        
        # also print the tables to check if the new tables exist
        res = await conn.execute(text("SELECT table_name FROM information_schema.tables WHERE table_schema='public';"))
        tables = [row[0] for row in res.fetchall()]
        print("Existing tables:", tables)
        
    await engine.dispose()

if __name__ == "__main__":
    asyncio.run(run())
