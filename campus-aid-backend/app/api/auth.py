"""
认证 API — 双通道认证
主通道：学号 + 密码（注册/登录）
辅助通道：邮箱 + 验证码（找回密码/绑定邮箱）
"""

import logging

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, EmailStr, Field
from redis.asyncio import Redis
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import get_db
from app.core.deps import get_current_user
from app.core.email import send_verification_email, verify_email_code
from app.core.ratelimit import RateLimiter
from app.core.redis import get_redis
from app.core.security import create_access_token, hash_password, verify_password
from app.models.user import User

logger = logging.getLogger(__name__)
_settings = get_settings()

router = APIRouter(prefix="/api/auth", tags=["auth"])


# ══════════════════════════════════════════════
#  Schemas
# ══════════════════════════════════════════════

class RegisterRequest(BaseModel):
    student_id: str = Field(..., min_length=4, max_length=30, pattern=r"^[a-zA-Z0-9_]+$")
    password: str = Field(..., min_length=6, max_length=64)
    nickname: str = Field(default="新用户", max_length=50)
    email: str | None = Field(default=None, max_length=100)


class LoginRequest(BaseModel):
    student_id: str = Field(..., min_length=4, max_length=30)
    password: str = Field(..., min_length=6, max_length=64)


class ForgotPasswordRequest(BaseModel):
    email: str = Field(..., max_length=100)


class ResetPasswordRequest(BaseModel):
    email: str = Field(..., max_length=100)
    code: str = Field(..., min_length=6, max_length=6)
    new_password: str = Field(..., min_length=6, max_length=64)


class BindEmailRequest(BaseModel):
    email: str = Field(..., max_length=100)
    code: str = Field(..., min_length=6, max_length=6)


# ══════════════════════════════════════════════
#  POST /api/auth/register — 注册
# ══════════════════════════════════════════════

@router.post(
    "/register",
    status_code=status.HTTP_201_CREATED,
    summary="学号注册",
    dependencies=[Depends(RateLimiter(times=5, seconds=60))],
)
async def register(
    body: RegisterRequest,
    db: AsyncSession = Depends(get_db),
) -> dict:
    """注册新用户：学号 + 密码（+ 可选邮箱）。"""
    # ── 学号查重 ──
    exists = await db.execute(
        select(User.id).where(User.student_id == body.student_id)
    )
    if exists.scalar_one_or_none() is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="该学号已被注册",
        )

    # ── 邮箱查重（如果提供了）──
    if body.email:
        email_exists = await db.execute(
            select(User.id).where(User.email == body.email)
        )
        if email_exists.scalar_one_or_none() is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="该邮箱已被绑定",
            )

    # ── 创建用户 ──
    user = User(
        student_id=body.student_id,
        password_hash=hash_password(body.password),
        nickname=body.nickname,
        email=body.email,
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)

    # ── 签发 JWT ──
    token = create_access_token(user.id, user.student_id)
    logger.info("User registered: id=%d student_id=%s", user.id, user.student_id)

    return {
        "access_token": token,
        "token_type": "bearer",
        "user": {
            "id": user.id,
            "student_id": user.student_id,
            "nickname": user.nickname,
        },
    }


# ══════════════════════════════════════════════
#  POST /api/auth/login — 登录
# ══════════════════════════════════════════════

@router.post(
    "/login",
    summary="学号登录",
    dependencies=[Depends(RateLimiter(times=10, seconds=60))],
)
async def login(
    body: LoginRequest,
    db: AsyncSession = Depends(get_db),
) -> dict:
    """学号 + 密码登录，返回 JWT。"""
    result = await db.execute(
        select(User).where(User.student_id == body.student_id)
    )
    user = result.scalar_one_or_none()

    if user is None or not verify_password(body.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="学号或密码错误",
        )

    token = create_access_token(user.id, user.student_id)
    logger.info("User logged in: id=%d student_id=%s", user.id, user.student_id)

    return {
        "access_token": token,
        "token_type": "bearer",
        "user": {
            "id": user.id,
            "student_id": user.student_id,
            "nickname": user.nickname,
        },
    }


# ══════════════════════════════════════════════
#  POST /api/auth/forgot-password — 发送找回密码验证码
# ══════════════════════════════════════════════

@router.post(
    "/forgot-password",
    summary="发送找回密码验证码",
    dependencies=[Depends(RateLimiter(times=3, seconds=60))],
)
async def forgot_password(
    body: ForgotPasswordRequest,
    db: AsyncSession = Depends(get_db),
    redis: Redis = Depends(get_redis),
) -> dict:
    """向绑定的邮箱发送验证码（用户须已绑定邮箱）。"""
    result = await db.execute(
        select(User).where(User.email == body.email)
    )
    user = result.scalar_one_or_none()

    if user is None:
        # 即使邮箱不存在也返回成功，防止探测用户是否注册
        return {"message": "如果邮箱已绑定，验证码已发送"}

    try:
        await send_verification_email(redis, body.email)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=str(e),
        )

    return {"message": "如果邮箱已绑定，验证码已发送"}


# ══════════════════════════════════════════════
#  POST /api/auth/reset-password — 验证码 + 重置密码
# ══════════════════════════════════════════════

@router.post(
    "/reset-password",
    summary="验证码重置密码",
    dependencies=[Depends(RateLimiter(times=5, seconds=60))],
)
async def reset_password(
    body: ResetPasswordRequest,
    db: AsyncSession = Depends(get_db),
    redis: Redis = Depends(get_redis),
) -> dict:
    """邮箱 + 验证码 → 重置密码。"""
    # ── 验证码校验 ──
    valid = await verify_email_code(redis, body.email, body.code)
    if not valid:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="验证码无效或已过期",
        )

    # ── 找到用户并更新密码 ──
    result = await db.execute(
        select(User).where(User.email == body.email)
    )
    user = result.scalar_one_or_none()

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="该邮箱未绑定任何账号",
        )

    user.password_hash = hash_password(body.new_password)
    await db.commit()
    logger.info("User %d reset password via email", user.id)

    return {"message": "密码重置成功，请使用新密码登录"}


# ══════════════════════════════════════════════
#  POST /api/auth/bind-email — 绑定邮箱（需登录）
# ══════════════════════════════════════════════

@router.post(
    "/send-email-code",
    summary="发送邮箱绑定验证码",
    dependencies=[Depends(RateLimiter(times=3, seconds=60, by_user=True))],
)
async def send_email_code(
    body: ForgotPasswordRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    redis: Redis = Depends(get_redis),
) -> dict:
    """已登录用户发送邮箱验证码（用于绑定邮箱）。"""
    # ── 邮箱查重 ──
    exists = await db.execute(
        select(User.id).where(User.email == body.email, User.id != user.id)
    )
    if exists.scalar_one_or_none() is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="该邮箱已被其他账号绑定",
        )

    try:
        await send_verification_email(redis, body.email)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=str(e),
        )

    return {"message": "验证码已发送"}


@router.post(
    "/bind-email",
    summary="绑定邮箱",
    dependencies=[Depends(RateLimiter(times=5, seconds=60, by_user=True))],
)
async def bind_email(
    body: BindEmailRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    redis: Redis = Depends(get_redis),
) -> dict:
    """验证码校验通过后绑定邮箱到当前用户。"""
    valid = await verify_email_code(redis, body.email, body.code)
    if not valid:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="验证码无效或已过期",
        )

    # ── 再次查重 ──
    exists = await db.execute(
        select(User.id).where(User.email == body.email, User.id != user.id)
    )
    if exists.scalar_one_or_none() is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="该邮箱已被其他账号绑定",
        )

    user.email = body.email
    await db.commit()
    logger.info("User %d bound email: %s", user.id, body.email)

    return {"message": "邮箱绑定成功"}


# ══════════════════════════════════════════════
#  GET /api/auth/me — 获取当前用户信息
# ══════════════════════════════════════════════

@router.get("/me", summary="获取当前用户信息")
async def get_me(user: User = Depends(get_current_user)) -> dict:
    return {
        "id": user.id,
        "student_id": user.student_id,
        "nickname": user.nickname,
        "email": user.email,
        "credit_score": user.credit_score,
        "balance_cent": user.balance_cent,
    }
