"""
多端安全 WebSocket 路由 — Redis Pub/Sub 群发
铁律 #4：
  - 多设备登录使用 set 存储同一 user_id 的多个 WebSocket
  - finally 块强制 discard + pop 清理僵尸连接（防 OOM）
  - 群发时先收集死连接，遍历结束后统一移除（防 RuntimeError）
"""

import asyncio
import json
import logging
from collections import defaultdict

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from redis.asyncio import Redis

from app.core.redis import get_redis

logger = logging.getLogger(__name__)

# ════════════════════════════════════════════
# 本地连接池：支持多设备（同一 user_id 可有多个 WS）
# ════════════════════════════════════════════
local_ws_connections: dict[int, set[WebSocket]] = defaultdict(set)

router = APIRouter(tags=["websocket"])

# ── Redis Pub/Sub 频道前缀 ──
_CHANNEL_PREFIX = "ws:user:"


@router.websocket("/ws/{user_id}")
async def websocket_endpoint(websocket: WebSocket, user_id: int) -> None:
    """
    WS 端点：
    1. accept → 加入连接池
    2. 循环接收客户端心跳 / 消息
    3. 任何异常（包括断网 RuntimeError）都用 except Exception 兜住
    4. finally 强制清理，防止僵尸连接 OOM
    """
    await websocket.accept()
    local_ws_connections[user_id].add(websocket)
    logger.info(
        "WS connected: user=%d, devices=%d",
        user_id,
        len(local_ws_connections[user_id]),
    )

    try:
        while True:
            # 接收客户端消息（心跳 / 指令）
            # 如果客户端断开，receive_text() 会抛出 WebSocketDisconnect
            data = await websocket.receive_text()
            logger.debug("WS recv user=%d: %s", user_id, data[:100])

    except WebSocketDisconnect:
        logger.info("WS disconnected gracefully: user=%d", user_id)

    except Exception:
        # ── 捕获所有广义异常 ──
        # 包括静默断网杀后台引发的 RuntimeError、
        # ConnectionResetError、asyncio.IncompleteReadError 等
        logger.exception("WS unexpected error: user=%d", user_id)

    finally:
        # ════════════════════════════════════════
        # 铁律 #4 核心：强制清理，无论任何异常都必须执行
        # ════════════════════════════════════════

        # 1. discard 当前 websocket（幂等，不存在也不报错）
        local_ws_connections[user_id].discard(websocket)

        # 2. 如果该 user_id 在本节点已无任何设备连接，
        #    必须用 pop 从字典中彻底抹除，防止空 set 累积导致 OOM
        if not local_ws_connections[user_id]:
            local_ws_connections.pop(user_id, None)
            logger.info("WS pool emptied: user=%d removed from dict", user_id)

        logger.info(
            "WS cleanup done: user=%d, remaining_users=%d",
            user_id,
            len(local_ws_connections),
        )


async def broadcast_to_user(user_id: int, message: str) -> None:
    """
    向指定 user_id 的所有设备群发消息。
    ⚠️ 避坑：不能边遍历 set 边修改 set（会抛 RuntimeError）。
    先收集死连接到临时列表，遍历结束后统一移除。
    """
    connections = local_ws_connections.get(user_id)
    if not connections:
        return

    # ── 收集发送失败的僵尸连接 ──
    dead: list[WebSocket] = []

    for ws in connections:
        try:
            await ws.send_text(message)
        except Exception:
            logger.warning("WS send failed for user=%d, marking as dead", user_id)
            dead.append(ws)

    # ── 遍历结束后统一移除死连接 ──
    for ws in dead:
        connections.discard(ws)

    # ── 如果全部死亡，清理空 set ──
    if not connections:
        local_ws_connections.pop(user_id, None)
        logger.info("All devices dead for user=%d, removed from dict", user_id)


async def broadcast_to_all(message: str) -> None:
    """
    向所有已连接的用户广播消息（用于任务大厅实时更新等场景）。
    """
    all_user_ids = list(local_ws_connections.keys())
    for uid in all_user_ids:
        await broadcast_to_user(uid, message)


async def pubsub_listener() -> None:
    """
    Redis Pub/Sub 监听协程。
    订阅 ws:user:* 模式，收到消息后调用 broadcast_to_user 群发。
    在 FastAPI lifespan 中以 asyncio.Task 启动。
    """
    redis: Redis = await get_redis()
    pubsub = redis.pubsub()
    await pubsub.psubscribe(f"{_CHANNEL_PREFIX}*")
    logger.info("Pub/Sub listener started, pattern=%s*", _CHANNEL_PREFIX)

    try:
        async for raw_message in pubsub.listen():
            if raw_message["type"] != "pmessage":
                continue

            # 频道格式: ws:user:123
            channel: str = raw_message["channel"]
            try:
                user_id = int(channel.split(":")[-1])
            except (ValueError, IndexError):
                logger.warning("Invalid Pub/Sub channel: %s", channel)
                continue

            data: str = raw_message["data"]
            logger.debug("Pub/Sub recv: channel=%s, data=%s", channel, data[:100])
            await broadcast_to_user(user_id, data)

    except asyncio.CancelledError:
        logger.info("Pub/Sub listener shutting down")
    finally:
        await pubsub.punsubscribe(f"{_CHANNEL_PREFIX}*")
        await pubsub.aclose()
        logger.info("Pub/Sub listener cleanup complete")
