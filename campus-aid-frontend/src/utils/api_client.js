/**
 * HTTP API 客户端 — 拦截器 + Token 注入 + 错误码处理
 *
 * 功能：
 *  - 每次请求自动从 localStorage 读 token → Authorization: Bearer <token>
 *  - 401 → 清 token 跳登录
 *  - 429 → Toast "操作太频繁"
 *  - 统一 JSON 解析
 */

const BASE_URL = import.meta.env.VITE_API_BASE_URL || '';

// ── Token 管理 ──

const TOKEN_KEY = 'access_token';

export function getToken() {
  return localStorage.getItem(TOKEN_KEY);
}

export function setToken(token) {
  localStorage.setItem(TOKEN_KEY, token);
}

export function clearToken() {
  localStorage.removeItem(TOKEN_KEY);
}

// ── Toast 工具（真实可视化弹窗，不再只是 console ）──

function showToast(message, durationMs = 3000) {
  if (typeof document === 'undefined') return;

  // 容器
  let container = document.getElementById('__toast-container');
  if (!container) {
    container = document.createElement('div');
    container.id = '__toast-container';
    Object.assign(container.style, {
      position: 'fixed', top: '20px', left: '50%', transform: 'translateX(-50%)',
      zIndex: '99999', display: 'flex', flexDirection: 'column', alignItems: 'center', gap: '8px',
      pointerEvents: 'none',
    });
    document.body.appendChild(container);
  }

  const el = document.createElement('div');
  el.textContent = message;
  Object.assign(el.style, {
    background: 'rgba(0,0,0,0.85)', color: '#fff', padding: '12px 24px',
    borderRadius: '12px', fontSize: '14px', fontWeight: '500',
    boxShadow: '0 4px 20px rgba(0,0,0,0.4)', backdropFilter: 'blur(12px)',
    transition: 'all 0.3s ease', opacity: '0', transform: 'translateY(-10px)',
    maxWidth: '90vw', textAlign: 'center', pointerEvents: 'auto',
  });
  container.appendChild(el);

  // 入场动画
  requestAnimationFrame(() => {
    el.style.opacity = '1';
    el.style.transform = 'translateY(0)';
  });

  // 自动消失
  setTimeout(() => {
    el.style.opacity = '0';
    el.style.transform = 'translateY(-10px)';
    setTimeout(() => el.remove(), 300);
  }, durationMs);
}

// 挂到全局供 Vue 组件使用
if (typeof window !== 'undefined') {
  window.__showToast = showToast;
}

// ── 核心请求函数 ──

/**
 * 带拦截器的 fetch 封装
 *
 * @param {string}  path     - API 路径，如 '/api/tasks'
 * @param {object}  options  - fetch options (method, body, headers...)
 * @returns {Promise<any>}   - 解析后的 JSON 响应
 */
export async function request(path, options = {}) {
  const url = `${BASE_URL}${path}`;

  // ── 1. 注入 Authorization Header ──
  const headers = new Headers(options.headers || {});

  const token = getToken();
  if (token) {
    headers.set('Authorization', `Bearer ${token}`);
  }

  // 默认 JSON Content-Type（非 FormData / 文件上传时）
  if (options.body && typeof options.body === 'string' && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json');
  }

  // ── 2. 发起请求 ──
  const response = await fetch(url, {
    ...options,
    headers,
    credentials: 'include',  // 跨域时携带 cookie / 凭证
  });

  // ── 3. 错误码拦截 ──

  // 401 → 清 token 跳登录
  if (response.status === 401) {
    clearToken();
    showToast('登录已过期，请重新登录');
    window.location.href = '/login';
    throw new Error('Unauthorized');
  }

  // 429 → 限流提示
  if (response.status === 429) {
    showToast('操作太频繁，请稍后再试');
    throw new Error('Rate Limited');
  }

  // 其他错误 (包括 409 — 由调用方自行处理)
  if (!response.ok) {
    const data = await response.json().catch(() => ({}));
    const error = new Error(data.detail || `HTTP ${response.status}`);
    error.status = response.status;
    error.data = data;
    throw error;
  }

  // ── 4. 正常返回 JSON ──
  return response.json();
}

// ── 便捷方法 ──

export const api = {
  get: (path, params) => {
    const query = params ? '?' + new URLSearchParams(params).toString() : '';
    return request(`${path}${query}`, { method: 'GET' });
  },

  post: (path, body) =>
    request(path, {
      method: 'POST',
      body: JSON.stringify(body),
    }),

  put: (path, body) =>
    request(path, {
      method: 'PUT',
      body: JSON.stringify(body),
    }),

  delete: (path) =>
    request(path, { method: 'DELETE' }),
};

export default api;
