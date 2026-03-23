"""
WatchdogLock — 基于 Redis 的分布式锁（带看门狗自动续期）
- 初始 TTL = 10s
- 加锁成功后自动启动后台协程每 3s 续期
- 释放锁使用 Lua 脚本校验 token 防误删
- 支持 async with 上下文管理器
"""

import asyncio
import uuid
import logging

from redis.asyncio import Redis

logger = logging.getLogger(__name__)

# Lua 脚本：只有持有正确 token 的客户端才能释放锁（防误删）
_UNLOCK_LUA = """
if redis.call("GET", KEYS[1]) == ARGV[1] then
    return redis.call("DEL", KEYS[1])
else
    return 0
end
"""

# 常量
_DEFAULT_TTL_SECONDS = 10
_WATCHDOG_INTERVAL_SECONDS = 3


class WatchdogLock:
    """
    用法::

        async with WatchdogLock(redis, "lock:task:123"):
            # 临界区
            ...
    """

    def __init__(
        self,
        redis: Redis,
        key: str,
        ttl: int = _DEFAULT_TTL_SECONDS,
        watchdog_interval: int = _WATCHDOG_INTERVAL_SECONDS,
    ) -> None:
        self._redis = redis
        self._key = key
        self._ttl = ttl
        self._watchdog_interval = watchdog_interval
        self._token = str(uuid.uuid4())
        self._watchdog_task: asyncio.Task | None = None

    # ── async with 入口 ──
    async def __aenter__(self) -> "WatchdogLock":
        acquired = await self._redis.set(
            self._key,
            self._token,
            nx=True,
            ex=self._ttl,
        )
        if not acquired:
            raise LockNotAcquiredError(f"Failed to acquire lock: {self._key}")

        # 启动看门狗续期协程
        self._watchdog_task = asyncio.create_task(self._watchdog_loop())
        logger.debug("Lock acquired: %s (token=%s)", self._key, self._token[:8])
        return self

    # ── async with 出口 ──
    async def __aexit__(self, exc_type, exc_val, exc_tb) -> None:  # type: ignore[no-untyped-def]
        # 1. 先停掉看门狗
        if self._watchdog_task is not None:
            self._watchdog_task.cancel()
            try:
                await self._watchdog_task
            except asyncio.CancelledError:
                pass
            self._watchdog_task = None

        # 2. Lua 脚本原子释放锁（校验 token）
        result = await self._redis.eval(
            _UNLOCK_LUA,
            1,
            self._key,
            self._token,
        )
        if result == 1:
            logger.debug("Lock released: %s", self._key)
        else:
            logger.warning("Lock already expired or stolen: %s", self._key)

        return False  # 不吞异常

    # ── 看门狗续期协程 ──
    async def _watchdog_loop(self) -> None:
        """每 watchdog_interval 秒续期一次 TTL。"""
        try:
            while True:
                await asyncio.sleep(self._watchdog_interval)
                # 只有自己持有锁时才续期（通过 token 校验）
                current = await self._redis.get(self._key)
                if current == self._token:
                    await self._redis.expire(self._key, self._ttl)
                    logger.debug("Lock renewed: %s (ttl=%ds)", self._key, self._ttl)
                else:
                    logger.warning("Lock lost during renewal: %s", self._key)
                    break
        except asyncio.CancelledError:
            # 正常退出
            pass


class LockNotAcquiredError(Exception):
    """锁获取失败异常"""
    pass
