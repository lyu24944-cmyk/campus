<template>
  <div class="pb-20 px-4 pt-4">
    <!-- 返回按钮 -->
    <button
      @click="goBack"
      class="flex items-center gap-1 text-white/50 text-sm mb-4
             hover:text-white transition"
    >
      ← 返回
    </button>

    <!-- 加载态 -->
    <div v-if="loading" class="text-center py-20">
      <div class="animate-spin text-3xl mb-3">⏳</div>
      <p class="text-white/40">加载中...</p>
    </div>

    <!-- 订单详情 -->
    <div v-else-if="order" class="space-y-4">
      <!-- 角色标识 + 状态 -->
      <div class="flex items-center justify-between">
        <div class="flex items-center gap-2">
          <span
            class="px-2 py-0.5 rounded-full text-[10px] font-semibold"
            :class="isPublisher ? 'bg-accent/20 text-accent' : 'bg-primary/20 text-primary-light'"
          >
            {{ isPublisher ? '📤 发单人' : '📋 接单人' }}
          </span>
          <span
            class="px-3 py-1 rounded-full text-xs font-semibold"
            :class="statusClass"
          >
            {{ statusLabel }}
          </span>
        </div>
        <span class="text-accent font-bold text-lg">
          ¥{{ (order.task_price_cent / 100).toFixed(2) }}
        </span>
      </div>

      <!-- 任务信息卡片 -->
      <div class="bg-surface-card rounded-2xl p-5 shadow-lg border border-white/5 space-y-3">
        <h2 class="text-lg font-bold text-white">{{ order.task_title }}</h2>

        <p v-if="order.task_description" class="text-white/50 text-sm leading-relaxed">
          {{ order.task_description }}
        </p>

        <div class="grid grid-cols-2 gap-3 text-sm">
          <div class="bg-white/5 rounded-xl p-3">
            <div class="text-white/30 text-xs mb-1">📍 取件地点</div>
            <div class="text-white font-medium">{{ order.pickup_location || '未指定' }}</div>
          </div>
          <div class="bg-white/5 rounded-xl p-3">
            <div class="text-white/30 text-xs mb-1">🏠 送达地点</div>
            <div class="text-white font-medium">{{ order.delivery_location || '未指定' }}</div>
          </div>
        </div>

        <div class="flex items-center gap-4 text-xs text-white/30">
          <span>📂 {{ order.category }}</span>
          <span>⏰ 截止 {{ formatTime(order.deadline) }}</span>
        </div>

        <!-- 附件图片 -->
        <div v-if="order.attachment_url" class="pt-2">
          <p class="text-xs text-white/30 mb-1">📎 取件码截图</p>
          <img
            :src="order.attachment_url"
            class="w-full max-h-48 object-contain rounded-xl border border-white/10"
            alt="取件码"
          />
        </div>
      </div>

      <!-- 费用明细 -->
      <div class="bg-surface-card rounded-2xl p-4 shadow-lg border border-white/5">
        <h3 class="text-sm font-semibold text-white/60 mb-3">💰 费用明细</h3>
        <div class="space-y-2 text-sm">
          <div class="flex justify-between text-white/50">
            <span>任务赏金</span>
            <span class="text-white">¥{{ (order.task_price_cent / 100).toFixed(2) }}</span>
          </div>
          <div class="flex justify-between text-white/50">
            <span>平台佣金 (10%)</span>
            <span class="text-red-400">-¥{{ (order.commission_cent / 100).toFixed(2) }}</span>
          </div>
          <div class="border-t border-white/10 pt-2 flex justify-between font-semibold">
            <span class="text-white/70">{{ isPublisher ? '接单人结算' : '实际结算' }}</span>
            <span class="text-green-400">¥{{ (order.settlement_cent / 100).toFixed(2) }}</span>
          </div>
        </div>
      </div>

      <!-- 送达凭证 (已上传) -->
      <div v-if="order.proof_url" class="bg-surface-card rounded-2xl p-4 shadow-lg border border-white/5">
        <h3 class="text-sm font-semibold text-white/60 mb-2">📸 送达凭证</h3>
        <img
          :src="order.proof_url"
          class="w-full max-h-60 object-contain rounded-xl border border-white/10"
          alt="送达凭证"
        />
      </div>

      <!-- 时间信息 -->
      <div class="bg-surface-card rounded-2xl p-4 shadow-lg border border-white/5">
        <h3 class="text-sm font-semibold text-white/60 mb-3">📅 时间线</h3>
        <div class="space-y-2 text-sm text-white/50">
          <div v-if="order.accepted_at" class="flex justify-between">
            <span>接单时间</span>
            <span class="text-white/70">{{ formatFullTime(order.accepted_at) }}</span>
          </div>
          <div v-if="order.completed_at" class="flex justify-between">
            <span>完成时间</span>
            <span class="text-white/70">{{ formatFullTime(order.completed_at) }}</span>
          </div>
          <div v-if="order.cancelled_at" class="flex justify-between">
            <span>取消时间</span>
            <span class="text-white/70">{{ formatFullTime(order.cancelled_at) }}</span>
          </div>
        </div>
      </div>

      <!-- ════════════════════════════════════ -->
      <!--        接单人操作区域               -->
      <!-- ════════════════════════════════════ -->

      <!-- 接单人 + accepted：上传凭证 + 确认送达 -->
      <div v-if="!isPublisher && order.order_status === 'accepted'" class="space-y-3 pt-2">
        <div class="bg-surface-card rounded-2xl p-4 shadow-lg border border-white/5">
          <h3 class="text-sm font-semibold text-white/60 mb-2">📸 上传送达凭证（必须）</h3>
          <label
            class="flex items-center justify-center gap-2 w-full h-28 rounded-xl
                   bg-white/5 border-2 border-dashed border-white/10
                   hover:border-primary/40 cursor-pointer transition"
          >
            <input type="file" accept="image/*" class="hidden" @change="handleProofSelect" />
            <template v-if="!proofPreview">
              <span class="text-3xl">📷</span>
              <span class="text-white/40 text-sm">点击上传凭证图片</span>
            </template>
            <img v-else :src="proofPreview" class="h-full rounded-lg object-contain" />
          </label>
          <p v-if="uploadingProof" class="text-xs text-primary-light mt-1 animate-pulse">
            ☁️ 上传中...
          </p>
        </div>

        <button
          @click="deliverOrder"
          :disabled="delivering || !proofFile"
          class="w-full py-3.5 rounded-xl font-semibold text-white
                 bg-gradient-to-r from-primary to-primary-dark
                 active:scale-[0.98] transition-all duration-200
                 disabled:opacity-50 disabled:cursor-not-allowed
                 shadow-lg shadow-primary/30"
        >
          {{ delivering ? '提交中...' : '📦 确认送达' }}
        </button>

        <button
          @click="cancelOrder"
          :disabled="cancelling"
          class="w-full py-3 rounded-xl font-medium text-white/70
                 bg-surface-card border border-white/10
                 hover:bg-red-500/20 hover:text-red-400
                 active:scale-[0.98] transition-all duration-200"
        >
          {{ cancelling ? '取消中...' : '❌ 取消接单' }}
        </button>
      </div>

      <!-- 接单人 + delivered：等待确认 -->
      <div v-else-if="!isPublisher && order.order_status === 'delivered'" class="pt-2">
        <div class="text-center py-6 bg-surface-card rounded-2xl border border-yellow-500/20">
          <div class="text-3xl mb-2">⏳</div>
          <p class="text-yellow-400 font-semibold">等待发单人确认完成</p>
          <p class="text-white/30 text-xs mt-1">凭证已上传，请耐心等待</p>
        </div>
      </div>

      <!-- ════════════════════════════════════ -->
      <!--        发单人操作区域               -->
      <!-- ════════════════════════════════════ -->

      <!-- 发单人 + accepted：等待送达 -->
      <div v-else-if="isPublisher && order.order_status === 'accepted'" class="pt-2">
        <div class="text-center py-6 bg-surface-card rounded-2xl border border-blue-500/20">
          <div class="text-3xl mb-2">🚴</div>
          <p class="text-blue-400 font-semibold">接单人正在处理中</p>
          <p class="text-white/30 text-xs mt-1">等待接单人完成任务并上传凭证</p>
        </div>

        <button
          @click="cancelOrder"
          :disabled="cancelling"
          class="w-full mt-3 py-3 rounded-xl font-medium text-white/70
                 bg-surface-card border border-white/10
                 hover:bg-red-500/20 hover:text-red-400
                 active:scale-[0.98] transition-all duration-200"
        >
          {{ cancelling ? '取消中...' : '❌ 取消订单' }}
        </button>
      </div>

      <!-- 发单人 + delivered：查看凭证 + 确认完成 -->
      <div v-else-if="isPublisher && order.order_status === 'delivered'" class="space-y-3 pt-2">
        <div class="bg-yellow-500/10 border-2 border-yellow-500/30 rounded-2xl p-4">
          <h3 class="text-sm font-semibold text-yellow-400 mb-2">🔔 接单人已送达，请确认</h3>
          <p class="text-white/40 text-xs">请查看上方凭证照片，确认任务已正确完成后点击下方按钮。</p>
        </div>

        <button
          @click="confirmOrder"
          :disabled="confirming"
          class="w-full py-3.5 rounded-xl font-semibold text-white
                 bg-gradient-to-r from-green-500 to-emerald-600
                 active:scale-[0.98] transition-all duration-200
                 disabled:opacity-50 disabled:cursor-not-allowed
                 shadow-lg shadow-green-500/30"
        >
          {{ confirming ? '确认中...' : '✅ 确认完成并结算' }}
        </button>
      </div>

      <!-- 通用 completed 状态 -->
      <div v-else-if="order.order_status === 'completed'" class="pt-2">
        <div class="text-center py-6 bg-surface-card rounded-2xl border border-green-500/20">
          <div class="text-3xl mb-2">✅</div>
          <p class="text-green-400 font-semibold">任务已完成</p>
          <p class="text-white/30 text-xs mt-1">
            {{ isPublisher ? '已确认完成' : `结算 ¥${(order.settlement_cent / 100).toFixed(2)}` }}
          </p>
        </div>
      </div>

      <!-- 通用 cancelled 状态 -->
      <div v-else-if="order.order_status === 'cancelled'" class="pt-2">
        <div class="text-center py-6 bg-surface-card rounded-2xl border border-red-500/20">
          <div class="text-3xl mb-2">❌</div>
          <p class="text-red-400 font-semibold">订单已取消</p>
          <p v-if="order.cancel_reason" class="text-white/30 text-xs mt-1">
            {{ order.cancel_reason }}
          </p>
        </div>
      </div>
    </div>

    <!-- 错误态 -->
    <div v-else class="text-center py-20">
      <div class="text-4xl mb-3">😵</div>
      <p class="text-white/40">订单加载失败</p>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import { api } from '../utils/api_client';
import uploadFile from '../utils/upload';

const route = useRoute();
const router = useRouter();
const orderId = route.params.orderId;

const order = ref(null);
const loading = ref(true);
const currentUserId = ref(null);

// 送达相关（接单人）
const proofFile = ref(null);
const proofPreview = ref(null);
const uploadingProof = ref(false);
const delivering = ref(false);
const cancelling = ref(false);

// 确认相关（发单人）
const confirming = ref(false);

// ── 角色判断（支持通过路由参数强制角色视图，优先用于"同时是发单人和接单人"的测试场景）──
const isPublisher = computed(() => {
  if (!order.value || !currentUserId.value) return false;
  
  // 1. 如果通过路由参数明确指定了角色，直接采用
  if (route.query.role === 'publisher') return true;
  if (route.query.role === 'taker') return false;

  // 2. 否则走默认逻辑
  if (order.value.taker_id === currentUserId.value) return false;
  return order.value.publisher_id === currentUserId.value;
});

// ── 状态标签 ──
const statusLabel = computed(() => {
  const map = {
    accepted: '🔄 进行中',
    delivered: '📦 已送达',
    completed: '✅ 已完成',
    cancelled: '❌ 已取消',
  };
  return map[order.value?.order_status] || order.value?.order_status;
});

const statusClass = computed(() => {
  const map = {
    accepted: 'bg-blue-500/20 text-blue-400',
    delivered: 'bg-yellow-500/20 text-yellow-400',
    completed: 'bg-green-500/20 text-green-400',
    cancelled: 'bg-red-500/20 text-red-400',
  };
  return map[order.value?.order_status] || 'bg-white/10 text-white/50';
});

// ── 加载当前用户 ──
async function fetchCurrentUser() {
  try {
    const me = await api.get('/api/auth/me');
    currentUserId.value = me.id;
  } catch (err) {
    console.error('Failed to fetch current user:', err);
  }
}

// ── 加载订单详情 ──
async function fetchOrder() {
  loading.value = true;
  try {
    order.value = await api.get(`/api/orders/${orderId}`);
  } catch (err) {
    window.__showToast?.(err.data?.detail || '加载订单失败');
  } finally {
    loading.value = false;
  }
}

// ── 选择凭证图片 ──
function handleProofSelect(e) {
  const file = e.target.files[0];
  if (!file) return;
  proofFile.value = file;
  proofPreview.value = URL.createObjectURL(file);
}

// ── 将 File 转成 base64 data URL ──
function fileToDataUrl(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(reader.result);
    reader.onerror = reject;
    reader.readAsDataURL(file);
  });
}

// ── 接单人：确认送达 ──
async function deliverOrder() {
  if (!proofFile.value) {
    return window.__showToast?.('请先上传送达凭证');
  }

  delivering.value = true;
  try {
    let proofUrl;

    uploadingProof.value = true;
    try {
      proofUrl = await uploadFile(proofFile.value);
    } catch (uploadErr) {
      console.warn('OSS upload failed, falling back to base64:', uploadErr);
      proofUrl = await fileToDataUrl(proofFile.value);
    }
    uploadingProof.value = false;

    await api.post(`/api/orders/${orderId}/deliver`, {
      proof_url: proofUrl,
    });

    window.__showToast?.('📦 送达成功，已通知发单人确认!');
    await fetchOrder();
  } catch (err) {
    window.__showToast?.(err.data?.detail || '送达失败');
  } finally {
    delivering.value = false;
    uploadingProof.value = false;
  }
}

// ── 发单人：确认完成 ──
async function confirmOrder() {
  confirming.value = true;
  try {
    const result = await api.post(`/api/orders/${orderId}/confirm`);
    window.__showToast?.(`✅ ${result.message}`);
    await fetchOrder();
  } catch (err) {
    window.__showToast?.(err.data?.detail || '确认失败');
  } finally {
    confirming.value = false;
  }
}

// ── 取消订单 ──
async function cancelOrder() {
  cancelling.value = true;
  try {
    await api.post(`/api/orders/${orderId}/cancel`);
    window.__showToast?.('✅ 订单已取消');
    await fetchOrder();
  } catch (err) {
    window.__showToast?.(err.data?.detail || '取消失败');
  } finally {
    cancelling.value = false;
  }
}

// ── 返回 ──
function goBack() {
  router.push({ name: 'Profile' });
}

// ── 时间格式化 ──
function formatTime(iso) {
  if (!iso) return '';
  const d = new Date(iso);
  return `${d.getMonth() + 1}/${d.getDate()} ${d.getHours()}:${String(d.getMinutes()).padStart(2, '0')}`;
}

function formatFullTime(iso) {
  if (!iso) return '';
  const d = new Date(iso);
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')} ${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`;
}

onMounted(async () => {
  await fetchCurrentUser();
  await fetchOrder();
});
</script>
