<template>
  <!-- ── 全局 Toast ── -->
  <Transition name="toast">
    <div
      v-if="toast.visible"
      class="fixed top-4 left-1/2 -translate-x-1/2 z-50 px-5 py-3 rounded-xl
             bg-primary/90 backdrop-blur-md text-white text-sm font-medium shadow-lg
             max-w-[90vw] text-center"
    >
      {{ toast.message }}
    </div>
  </Transition>

  <!-- ── 底部导航栏 ── -->
  <router-view v-slot="{ Component }">
    <component :is="Component" />
  </router-view>

  <nav
    v-if="showNav"
    class="fixed bottom-0 inset-x-0 bg-surface-card/95 backdrop-blur border-t border-white/10
           flex justify-around items-center h-14 safe-bottom z-40"
  >
    <router-link to="/" class="flex flex-col items-center gap-0.5 text-xs"
      :class="route.name === 'TaskHall' ? 'text-primary-light' : 'text-white/50'"
    >
      <span class="text-lg">🏠</span>
      <span>大厅</span>
    </router-link>
    <router-link to="/publish" class="flex flex-col items-center gap-0.5 text-xs"
      :class="route.name === 'PublishTask' ? 'text-primary-light' : 'text-white/50'"
    >
      <span class="text-lg">📝</span>
      <span>发单</span>
    </router-link>
    <router-link to="/profile" class="flex flex-col items-center gap-0.5 text-xs"
      :class="route.name === 'Profile' ? 'text-primary-light' : 'text-white/50'"
    >
      <span class="text-lg">👤</span>
      <span>我的</span>
    </router-link>
  </nav>
</template>

<script setup>
import { reactive, computed, onMounted } from 'vue';
import { useRoute } from 'vue-router';
import { getToken } from './utils/api_client';
import { useWebSocket } from './composables/useWebSocket';

const route = useRoute();

// ── 底部导航：登录/注册/找回密码页隐藏 ──
const showNav = computed(() => !route.meta.guest && getToken());

// ── 全局 Toast ──
const toast = reactive({ visible: false, message: '', timer: null });

function showToast(msg, duration = 3000) {
  toast.message = msg;
  toast.visible = true;
  clearTimeout(toast.timer);
  toast.timer = setTimeout(() => { toast.visible = false; }, duration);
}

// ── 暴露到 window 供 api_client 调用 ──
window.__showToast = showToast;

// ── WebSocket 全局监听 ──
const userId = computed(() => {
  try {
    const token = getToken();
    if (!token) return null;
    // 简易解析 JWT payload（仅取 sub 字段）
    const payload = JSON.parse(atob(token.split('.')[1]));
    return payload.sub || payload.user_id || 1;
  } catch {
    return 1; // fallback
  }
});

const { isConnected } = useWebSocket(userId.value || 1, {
  onMessage(data) {
    // ── 收到推送通知 → 弹 Toast ──
    const messages = {
      order_paid: '💰 买家已付款，请尽快发货！',
      order_delivered: '📦 卖家已发货，请及时确认收货！',
      order_completed: '🎉 交易已完成，佣金已到账！',
      order_cancelled: '⚠️ 对方已取消订单',
      order_refunding: '🔔 买家申请了退款，请及时处理',
      order_refunded: '💸 卖家已同意退款',
      task_expired: '⏰ 您的任务已超时过期',
      task_approved: '✅ 任务审核通过，已上架大厅',
    };

    // 大厅实时更新：派发自定义事件供 Market 监听
    if (data.type === 'task_hall_update') {
      window.dispatchEvent(new CustomEvent('task-hall-update', { detail: data }));
      return; // 不弹 Toast
    }

    // 订单状态变更：派发自定义事件供 Profile 监听
    const orderEvents = ['order_paid', 'order_delivered', 'order_completed', 'order_cancelled', 'order_refunding', 'order_refunded'];
    if (orderEvents.includes(data.type)) {
      window.dispatchEvent(new CustomEvent('order-status-update', { detail: data }));
    }

    const msg = messages[data.type] || data.message;
    if (msg) showToast(msg);
  },
  onMaxRetriesExceeded() {
    showToast('网络连接失败，请刷新页面重试', 5000);
  },
});
</script>
