"""
Redis 异步连接池（redis.asyncio）
铁律 #3：只有 Worker 可以调用 ZADD，API 层严禁接触 ZSET。
"""

from redis.asyncio import Redis

from app.core.config import get_settings

_settings = get_settings()

# 模块级连接池实例（惰性连接）
redis_pool: Redis = Redis.from_url(
    _settings.REDIS_URL,
    decode_responses=True,
)


async def get_redis() -> Redis:
    """返回全局 Redis 连接池实例。"""
    return redis_pool


async def close_redis() -> None:
    """优雅关闭连接池。"""
    await redis_pool.aclose()
