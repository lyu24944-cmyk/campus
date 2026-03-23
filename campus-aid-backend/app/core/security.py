"""
安全工具 — bcrypt 密码哈希 + JWT 签发/验证
"""

from datetime import datetime, timedelta, timezone

import bcrypt
import jwt

from app.core.config import get_settings

_settings = get_settings()


# ══════════════════════════════════════════════
#  密码哈希（bcrypt）
# ══════════════════════════════════════════════

def hash_password(plain: str) -> str:
    """明文 → bcrypt 哈希。"""
    return bcrypt.hashpw(plain.encode(), bcrypt.gensalt()).decode()


def verify_password(plain: str, hashed: str) -> bool:
    """校验明文是否匹配哈希。"""
    return bcrypt.checkpw(plain.encode(), hashed.encode())


# ══════════════════════════════════════════════
#  JWT 签发 / 验证
# ══════════════════════════════════════════════

def create_access_token(user_id: int, student_id: str) -> str:
    """签发 JWT，payload 中携带 sub(user_id) 和 student_id。"""
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user_id),
        "student_id": student_id,
        "iat": now,
        "exp": now + timedelta(minutes=_settings.JWT_EXPIRE_MINUTES),
    }
    return jwt.encode(payload, _settings.JWT_SECRET, algorithm=_settings.JWT_ALGORITHM)


def decode_access_token(token: str) -> dict:
    """解码 JWT，失败抛 jwt.PyJWTError。"""
    return jwt.decode(token, _settings.JWT_SECRET, algorithms=[_settings.JWT_ALGORITHM])
