"""
OSS 服务层 — S3 兼容预签名 URL 生成
使用 aioboto3 异步客户端，兼容 AWS S3 / MinIO / 阿里云 OSS 等。

安全策略：
  - 前端原始文件名绝不可信，服务端用 uuid4().hex 重命名
  - object_key 格式：uploads/{YYYYMMDD}/{uuid}.{ext}
"""

from datetime import datetime, timezone
from uuid import uuid4

import aioboto3

from app.core.config import get_settings

_settings = get_settings()

# ── 全局 aioboto3 会话（进程级复用）──
_session = aioboto3.Session()


# ── MIME 类型映射 ──
_EXT_TO_MIME: dict[str, str] = {
    "jpg": "image/jpeg",
    "jpeg": "image/jpeg",
    "png": "image/png",
    "gif": "image/gif",
    "webp": "image/webp",
    "bmp": "image/bmp",
    "heic": "image/heic",
    "heif": "image/heif",
}


async def generate_presigned_upload_url(
    user_id: int,
    file_ext: str,
) -> dict[str, str]:
    """
    生成 PUT 预签名 URL + 最终访问 URL。

    Args:
        user_id: 当前用户 ID（记录到 object_key 路径中便于审计）
        file_ext: 文件后缀（不含点号），如 'jpg', 'png'

    Returns:
        {
            "upload_url": "https://...",   # 前端 PUT 直传用
            "view_url": "https://...",     # 传完后提交给 Task/Order 的访问地址
            "object_key": "uploads/..."    # 纯 key，用于内部审计
        }
    """
    # ── 1. 安全的 object_key（uuid 重命名 + 日期分片）──
    date_prefix = datetime.now(timezone.utc).strftime("%Y%m%d")
    unique_name = uuid4().hex
    object_key = f"uploads/{date_prefix}/{user_id}_{unique_name}.{file_ext}"
    content_type = _EXT_TO_MIME.get(file_ext, "application/octet-stream")

    # ── 2. 生成预签名 PUT URL ──
    async with _session.client(
        "s3",
        endpoint_url=_settings.S3_ENDPOINT_URL,
        aws_access_key_id=_settings.S3_ACCESS_KEY,
        aws_secret_access_key=_settings.S3_SECRET_KEY,
        region_name=_settings.S3_REGION,
    ) as s3_client:
        upload_url: str = await s3_client.generate_presigned_url(
            ClientMethod="put_object",
            Params={
                "Bucket": _settings.S3_BUCKET,
                "Key": object_key,
                "ContentType": content_type,
            },
            ExpiresIn=_settings.S3_PRESIGN_EXPIRES,
        )

    # ── 3. 拼接公网访问 URL ──
    view_url = f"{_settings.S3_PUBLIC_URL}/{object_key}"

    return {
        "upload_url": upload_url,
        "view_url": view_url,
        "object_key": object_key,
        "content_type": content_type,
    }
