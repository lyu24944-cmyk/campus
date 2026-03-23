"""
Worker 节点入口 — 纯后台消费进程（无 FastAPI）
独立进程运行 outbox 消费者 + ZSET 延迟队列消费者。

启动方式：python -m app.worker_main
优雅关闭：Ctrl+C / SIGTERM / SIGINT
"""

import asyncio
import logging
import signal
import sys

from app.core.database import engine
from app.core.redis import close_redis
from app.worker.outbox_consumer import consume_outbox_loop
from app.worker.delay_queue import consume_delay_queue_loop

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


async def _shutdown(tasks: list[asyncio.Task]) -> None:
    """优雅关闭：取消所有协程 → 释放 DB / Redis 连接池。"""
    logger.info("Worker shutting down, cancelling %d tasks...", len(tasks))

    for t in tasks:
        t.cancel()

    results = await asyncio.gather(*tasks, return_exceptions=True)
    for i, result in enumerate(results):
        if isinstance(result, Exception) and not isinstance(result, asyncio.CancelledError):
            logger.error("Task %d exited with error: %s", i, result)

    # ── 释放连接池 ──
    await engine.dispose()
    logger.info("DB engine disposed")

    await close_redis()
    logger.info("Redis closed, worker cleanup complete")


async def main() -> None:
    """
    Worker 主函数：
    并发运行 outbox 消费者 + 延迟队列消费者。
    捕获系统信号实现优雅关闭。
    """
    logger.info("Worker node starting...")

    # ── 启动两个消费协程 ──
    outbox_task = asyncio.create_task(
        consume_outbox_loop(), name="outbox_consumer"
    )
    delay_task = asyncio.create_task(
        consume_delay_queue_loop(), name="delay_queue_consumer"
    )
    worker_tasks = [outbox_task, delay_task]

    # ── 注册信号处理（Unix: SIGTERM / SIGINT）──
    loop = asyncio.get_running_loop()

    def _signal_handler() -> None:
        logger.info("Received shutdown signal")
        for t in worker_tasks:
            t.cancel()

    # Windows 不支持 loop.add_signal_handler，使用 try/except 兜底
    try:
        for sig in (signal.SIGTERM, signal.SIGINT):
            loop.add_signal_handler(sig, _signal_handler)
    except NotImplementedError:
        # Windows 上 add_signal_handler 不可用，
        # 依赖 KeyboardInterrupt 触发 finally 清理
        logger.info("Signal handlers not supported on this platform, using KeyboardInterrupt fallback")

    try:
        # ── 容错并发：return_exceptions=True 防止一个崩溃拖垮另一个 ──
        results = await asyncio.gather(*worker_tasks, return_exceptions=True)

        # 如果 gather 正常返回（非 cancel），说明某个协程意外退出
        for i, result in enumerate(results):
            if isinstance(result, Exception):
                logger.error("Worker task %d exited with error: %s", i, result)
            else:
                logger.warning("Worker task %d exited unexpectedly", i)

    except asyncio.CancelledError:
        logger.info("Worker tasks cancelled")

    finally:
        await _shutdown(
            [t for t in worker_tasks if not t.done()]
        )


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Worker interrupted by KeyboardInterrupt")
        sys.exit(0)
