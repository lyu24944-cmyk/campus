"""
Redis Lua 原子限流器 — 固定窗口算法
通过 redis.eval 执行 Lua 脚本，保证"读取-判断-累加-设置过期"的绝对原子性。

使用方式：
  @router.post("/endpoint", dependencies=[Depends(RateLimiter(times=5, seconds=60))])
"""

import logging

from fastapi import Depends, HTTPException, Request, status
from redis.asyncio import Redis

from app.core.redis import get_redis

logger = logging.getLogger(__name__)

# ══════════════════════════════════════════════
#  Lua 脚本：固定窗口限流（原子性保证）
#
#  KEYS[1] = 限流 key
#  ARGV[1] = 最大允许次数
#  ARGV[2] = 窗口时长（秒）
#
#  返回值：
#    0 = 放行（计数 +1 成功）
#    1 = 拦截（已达上限）
# ══════════════════════════════════════════════
_LUA_FIXED_WINDOW = """
local key = KEYS[1]
local limit = tonumber(ARGV[1])
local window = tonumber(ARGV[2])

local current = tonumber(redis.call('GET', key) or '0')

if current >= limit then
    return 1
end

current = redis.call('INCR', key)
if current == 1 then
    redis.call('EXPIRE', key, window)
end

return 0
"""


class RateLimiter:
    """
    FastAPI 可注入限流依赖项。

    标识策略：
      - 未登录场景（如 /login）：以客户端真实 IP 为 key
      - 已登录场景：以 user_id 为 key（需在 Request.state 中设置）

    用法：
      # IP 限流（每分钟 5 次）
      @router.post("/login", dependencies=[Depends(RateLimiter(times=5, seconds=60))])

      # 用户限流（每 10 秒 1 次）
      @router.post("/tasks", dependencies=[Depends(RateLimiter(times=1, seconds=10, by_user=True))])
    """

    def __init__(
        self,
        times: int,
        seconds: int,
        *,
        by_user: bool = False,
        key_prefix: str = "rl",
    ) -> None:
        self.times = times
        self.seconds = seconds
        self.by_user = by_user
        self.key_prefix = key_prefix

    async def __call__(
        self,
        request: Request,
        redis: Redis = Depends(get_redis),
    ) -> None:
        # ── 1. 确定限流标识 ──
        if self.by_user:
            # 已登录场景：优先从 request.state 获取 user_id
            user_id = getattr(request.state, "user_id", None)
            if user_id is None:
                # JWT 中间件尚未实现时的兜底
                user_id = 0
            identifier = f"user:{user_id}"
        else:
            # 未登录场景：使用客户端真实 IP
            identifier = f"ip:{_get_real_ip(request)}"

        # ── 2. 构造 Redis key ──
        # 将路由路径编入 key，不同接口独立计数
        route_tag = request.url.path.replace("/", ":")
        redis_key = f"{self.key_prefix}:{route_tag}:{identifier}"

        # ── 3. 执行 Lua 脚本（原子性！）──
        blocked: int = await redis.eval(
            _LUA_FIXED_WINDOW,
            1,            # numkeys
            redis_key,    # KEYS[1]
            str(self.times),    # ARGV[1]
            str(self.seconds),  # ARGV[2]
        )

        if blocked:
            logger.warning(
                "Rate limited: key=%s, limit=%d/%ds",
                redis_key,
                self.times,
                self.seconds,
            )
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=f"请求过于频繁，请 {self.seconds} 秒后再试",
            )


def _get_real_ip(request: Request) -> str:
    """
    提取客户端真实 IP。
    优先读取 X-Forwarded-For（反向代理场景），fallback 到 client.host。
    """
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        # X-Forwarded-For 格式: client, proxy1, proxy2
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"
