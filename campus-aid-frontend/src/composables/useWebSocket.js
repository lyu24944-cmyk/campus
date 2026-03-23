/**
 * WebSocket 通信封装 — 断线指数退避重连 + 最大重试上限
 *
 * 校园网环境频繁断线，必须自动重连。
 * 退避策略：1s → 2s → 4s → 8s → ... → 最大 30s
 * 安全上限：最多连续重试 10 次后停止，防止浏览器卡死
 *
 * 用法（Vue3 Composition API）:
 *   const { messages, isConnected, send, close, reconnect } = useWebSocket(userId);
 */

import { ref, onMounted, onUnmounted } from 'vue';

const WS_BASE_URL = import.meta.env.VITE_WS_BASE_URL || `ws://${window.location.host}`;

// ── 退避参数 ──
const INITIAL_RETRY_DELAY = 1000;   // 1 秒
const MAX_RETRY_DELAY     = 30000;  // 30 秒
const BACKOFF_MULTIPLIER  = 2;
const MAX_RETRY_COUNT     = 10;     // ⚠️ 最大连续重试次数，防死循环

/**
 * Vue3 Composition API Hook — WebSocket 自动重连
 *
 * @param {number|string} userId - 当前登录用户 ID
 * @param {object} options - 配置项
 * @param {function} options.onMessage - 收到消息回调（接收 parsedData）
 * @param {function} options.onMaxRetriesExceeded - 重试耗尽回调（可弹 UI 提示）
 * @returns {{ messages, isConnected, send, close, reconnect }}
 */
export function useWebSocket(userId, options = {}) {
  const messages     = ref([]);
  const isConnected  = ref(false);

  let ws             = null;
  let retryDelay     = INITIAL_RETRY_DELAY;
  let retryCount     = 0;
  let retryTimer     = null;
  let intentionalClose = false;

  function connect() {
    if (ws && (ws.readyState === WebSocket.CONNECTING || ws.readyState === WebSocket.OPEN)) {
      return; // 已连接或连接中，不重复建连
    }

    const url = `${WS_BASE_URL}/ws/${userId}`;
    console.log(`[WS] Connecting to ${url} (attempt ${retryCount + 1})...`);

    ws = new WebSocket(url);

    // ── 连接成功 ──
    ws.onopen = () => {
      console.log('[WS] Connected');
      isConnected.value = true;
      retryDelay = INITIAL_RETRY_DELAY; // 重置退避时间
      retryCount = 0;                    // 重置重试计数
    };

    // ── 收到消息 ──
    ws.onmessage = (event) => {
      let data;
      try {
        data = JSON.parse(event.data);
      } catch {
        data = { raw: event.data };
      }

      messages.value.push(data);

      // 限制内存中消息条数
      if (messages.value.length > 200) {
        messages.value = messages.value.slice(-100);
      }

      // 回调
      if (options.onMessage) {
        options.onMessage(data);
      }
    };

    // ── 连接关闭 → 指数退避重连（有上限）──
    ws.onclose = (event) => {
      console.log(`[WS] Closed (code=${event.code})`);
      isConnected.value = false;
      ws = null;

      if (intentionalClose) {
        return;
      }

      // ⚠️ 超过最大重试次数 → 停止重连
      if (retryCount >= MAX_RETRY_COUNT) {
        console.warn(`[WS] Max retries (${MAX_RETRY_COUNT}) exceeded, giving up.`);
        if (options.onMaxRetriesExceeded) {
          options.onMaxRetriesExceeded();
        }
        return;
      }

      retryCount++;
      console.log(`[WS] Reconnecting in ${retryDelay}ms (${retryCount}/${MAX_RETRY_COUNT})...`);
      retryTimer = setTimeout(() => {
        retryDelay = Math.min(retryDelay * BACKOFF_MULTIPLIER, MAX_RETRY_DELAY);
        connect();
      }, retryDelay);
    };

    // ── 错误处理 ──
    ws.onerror = (error) => {
      console.error('[WS] Error:', error);
      // onerror 后会自动触发 onclose，不需要这里重连
    };
  }

  /**
   * 主动发送消息
   * @param {object|string} data
   */
  function send(data) {
    if (ws && ws.readyState === WebSocket.OPEN) {
      ws.send(typeof data === 'string' ? data : JSON.stringify(data));
    } else {
      console.warn('[WS] Cannot send, not connected');
    }
  }

  /**
   * 主动关闭（不触发重连）
   */
  function close() {
    intentionalClose = true;
    if (retryTimer) {
      clearTimeout(retryTimer);
      retryTimer = null;
    }
    if (ws) {
      ws.close();
      ws = null;
    }
    isConnected.value = false;
  }

  /**
   * 手动重连（重试耗尽后，UI 可调用此方法恢复）
   */
  function reconnect() {
    close();
    intentionalClose = false;
    retryDelay = INITIAL_RETRY_DELAY;
    retryCount = 0;
    connect();
  }

  // ── 生命周期 ──
  onMounted(() => {
    if (userId) {
      connect();
    }
  });

  onUnmounted(() => {
    close();
  });

  return {
    messages,
    isConnected,
    send,
    close,
    reconnect,  // 暴露手动重连方法
  };
}

export default useWebSocket;
