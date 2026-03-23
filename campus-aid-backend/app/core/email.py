"""
邮件服务 — 异步 SMTP 发送验证码
验证码存 Redis（5 分钟过期），防止重复发送（60 秒冷却）。
"""

import logging
import random
import string
from email.message import EmailMessage

import aiosmtplib
from redis.asyncio import Redis

from app.core.config import get_settings

logger = logging.getLogger(__name__)
_settings = get_settings()

# Redis key 前缀
_CODE_PREFIX = "email_code:"        # email_code:{email} → "123456"
_COOLDOWN_PREFIX = "email_cd:"      # email_cd:{email} → "1"（60秒冷却）

CODE_EXPIRE_SECONDS = 300           # 验证码有效期 5 分钟
COOLDOWN_SECONDS = 60               # 发送冷却期 60 秒


def _generate_code(length: int = 6) -> str:
    """生成纯数字验证码。"""
    return "".join(random.choices(string.digits, k=length))


async def send_verification_email(redis: Redis, email: str) -> None:
    """
    发送邮箱验证码：
    1. 检查冷却期
    2. 生成 6 位验证码存 Redis
    3. 通过 SMTP 发送邮件
    """
    # ── 冷却检查 ──
    cd_key = f"{_COOLDOWN_PREFIX}{email}"
    if await redis.exists(cd_key):
        raise ValueError("验证码发送太频繁，请 60 秒后再试")

    # ── 生成验证码并存 Redis ──
    code = _generate_code()
    code_key = f"{_CODE_PREFIX}{email}"
    await redis.set(code_key, code, ex=CODE_EXPIRE_SECONDS)
    await redis.set(cd_key, "1", ex=COOLDOWN_SECONDS)

    # ── 构造邮件 ──
    msg = EmailMessage()
    msg["Subject"] = f"【校园互助】验证码：{code}"
    msg["From"] = _settings.SMTP_USER
    msg["To"] = email
    msg.set_content(
        f"您的验证码是：{code}\n\n"
        f"有效期 5 分钟，请勿将验证码告知他人。\n\n"
        f"— 校园互助平台"
    )

    # ── 异步发送 ──
    try:
        await aiosmtplib.send(
            msg,
            hostname=_settings.SMTP_HOST,
            port=_settings.SMTP_PORT,
            username=_settings.SMTP_USER,
            password=_settings.SMTP_PASSWORD,
            use_tls=_settings.SMTP_USE_TLS,
        )
        logger.info("Verification email sent to %s", email)
    except Exception as e:
        logger.error("Failed to send email to %s: %s", email, e)
        raise ValueError("邮件发送失败，请稍后重试") from e


async def verify_email_code(redis: Redis, email: str, code: str) -> bool:
    """校验验证码，正确则删除（一次性使用）。"""
    code_key = f"{_CODE_PREFIX}{email}"
    stored = await redis.get(code_key)
    if stored is None:
        return False
    if stored.decode() != code:
        return False
    await redis.delete(code_key)
    return True
