"""
应用配置 — pydantic-settings
所有敏感信息通过环境变量 / .env 注入，代码中零硬编码。
"""

from functools import lru_cache

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # ── PostgreSQL (asyncpg) ──
    DATABASE_URL: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/campus_aid"

    # ── Redis ──
    REDIS_URL: str = "redis://localhost:6379/0"

    # ── Outbox 消费者轮询间隔（秒）──
    OUTBOX_POLL_SECONDS: float = 2.0

    # ── Redis key：任务截止时间延迟队列 ──
    TASK_DEADLINE_ZSET_KEY: str = "task:deadlines"

    # ── OSS / S3 / MinIO ──
    S3_ENDPOINT_URL: str = "http://localhost:9000"
    S3_ACCESS_KEY: str = "minioadmin"
    S3_SECRET_KEY: str = "minioadmin"
    S3_BUCKET: str = "campus-aid"
    S3_REGION: str = "us-east-1"
    S3_PRESIGN_EXPIRES: int = 60  # 预签名 URL 有效期（秒）
    # 公网可访问的 Bucket 基础 URL（用于拼接 view_url）
    S3_PUBLIC_URL: str = "http://localhost:9000/campus-aid"

    # ── CORS ──
    FRONTEND_URL: str = "http://localhost:5173"

    # ── JWT ──
    JWT_SECRET: str = "CHANGE_ME_IN_PRODUCTION_use_openssl_rand_hex_32"
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRE_MINUTES: int = 1440  # 24 小时

    # ── SMTP（邮箱验证码）──
    SMTP_HOST: str = "smtp.qq.com"
    SMTP_PORT: int = 465
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""       # QQ 邮箱授权码
    SMTP_USE_TLS: bool = True

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}


@lru_cache
def get_settings() -> Settings:
    return Settings()
