"""
图片直传 API — GET /api/upload/presigned-url
客户端获取预签名 URL 后直传 OSS，后端零带宽消耗。

安全策略：
  - 后缀名白名单严格校验，拒绝一切可执行 / HTML 类后缀
  - uuid4 重命名，绝不信任前端文件名
"""

import logging

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.core.oss import generate_presigned_upload_url
from app.core.deps import get_current_user
from app.models.user import User

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/upload", tags=["upload"])

# ── 安全白名单：仅允许图片格式 ──
_ALLOWED_EXTENSIONS: frozenset[str] = frozenset({
    "jpg", "jpeg", "png", "gif", "webp", "bmp", "heic", "heif",
})


@router.get(
    "/presigned-url",
    summary="获取 OSS 预签名上传 URL",
)
async def get_presigned_url(
    file_ext: str = Query(
        ...,
        min_length=1,
        max_length=10,
        description="文件后缀名（不含点号），如 jpg, png",
        examples=["jpg"],
    ),
    current_user: User = Depends(get_current_user),
) -> dict:
    """
    生成一对 URL：
    - `upload_url`：前端用 HTTP PUT 直传文件到 OSS（有效期 60s）
    - `view_url`：传完后，前端提交给 Task/Order 接口的图片访问地址

    ⚠️ 核心安全：
    1. 后缀名白名单校验 — 拒绝 html, sh, exe, php 等一切非图片后缀
    2. 服务端 uuid4 重命名 — 前端原始文件名不可信，不会出现在 URL 中
    """
    current_user_id = current_user.id

    # ── 1. 后缀白名单校验 ──
    ext = file_ext.lower().strip().lstrip(".")
    if ext not in _ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"不允许的文件类型 '{file_ext}'，仅支持: {', '.join(sorted(_ALLOWED_EXTENSIONS))}",
        )

    # ── 2. 生成预签名 URL ──
    try:
        result = await generate_presigned_upload_url(
            user_id=current_user_id,
            file_ext=ext,
        )
    except Exception:
        logger.exception("Failed to generate presigned URL")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="生成上传地址失败，请稍后重试",
        )

    logger.info(
        "Presigned URL generated for user %d: %s",
        current_user_id,
        result["object_key"],
    )

    return {
        "upload_url": result["upload_url"],
        "view_url": result["view_url"],
        "content_type": result["content_type"],
    }
