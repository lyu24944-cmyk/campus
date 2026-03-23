/**
 * OSS 直传封装 — 严格两步分离
 *
 * ⚠️ 致命要点：
 *  - 第一步：调后端 API 获取 presigned URL（带 JWT）
 *  - 第二步：fetch PUT 到 OSS（绝不带 JWT！否则签名报 403）
 */

import { api } from './api_client';

/**
 * 两步直传：后端签 URL → 前端 PUT 到 OSS
 *
 * @param {File}   file     - 前端 File 对象
 * @returns {Promise<string>} - 上传成功后的图片访问 URL (view_url)
 */
export async function uploadFile(file) {
  // ── 提取后缀名 ──
  const fileName = file.name || '';
  const dotIndex = fileName.lastIndexOf('.');
  const fileExt = dotIndex > 0 ? fileName.substring(dotIndex + 1).toLowerCase() : 'jpg';

  // ═══════════════════════════════════════════
  //  第一步：调后端 API 获取预签名 URL（带 JWT）
  // ═══════════════════════════════════════════
  const presignData = await api.get('/api/upload/presigned-url', {
    file_ext: fileExt,
  });

  const { upload_url, view_url } = presignData;

  // ═══════════════════════════════════════════
  //  第二步：原生 fetch PUT 到 OSS（⚠️ 绝对不带 JWT）
  // ═══════════════════════════════════════════
  const uploadResponse = await fetch(upload_url, {
    method: 'PUT',
    body: file,
    headers: {
      'Content-Type': file.type || 'application/octet-stream',
    },
    // ⚠️ 不设置 credentials，不附带 Authorization
    // 否则 S3 签名校验会因多余 Header 报 403
  });

  if (!uploadResponse.ok) {
    throw new Error(`文件上传失败：HTTP ${uploadResponse.status}`);
  }

  // ── 返回可访问的图片 URL ──
  return view_url;
}

export default uploadFile;
