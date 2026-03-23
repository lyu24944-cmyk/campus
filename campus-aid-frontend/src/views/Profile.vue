<template>
  <div class="max-w-4xl mx-auto px-4 py-8 min-h-screen">
    <!-- Header -->
    <div class="flex items-center justify-between mb-8">
      <h1 class="text-2xl font-bold text-white">个人中心</h1>
      <div class="flex items-center gap-4">
        <div class="text-right">
          <div class="text-sm text-white/50">我的余额</div>
          <div class="text-xl font-bold text-primary">¥{{ (userStore.user?.balance_cent / 100 || 0).toFixed(2) }}</div>
        </div>
        <button @click="logout" class="px-4 py-2 rounded-xl bg-surface-input text-white/70 hover:text-white border border-white/5 hover:border-white/20 transition-all text-sm">
          退出账号
        </button>
      </div>
    </div>

    <!-- Tabs -->
    <div class="flex gap-4 border-b border-white/10 mb-6 font-medium">
      <button 
        v-for="tab in ['buy', 'sell']" 
        :key="tab"
        @click="switchTab(tab)"
        class="pb-3 px-2 text-sm border-b-2 transition-all duration-300"
        :class="activeTab === tab ? 'border-primary text-primary' : 'border-transparent text-white/50 hover:text-white/80'"
      >
        {{ tab === 'buy' ? '我买到的' : '我卖出的' }}
      </button>
    </div>

    <!-- 订单列表 -->
    <div v-if="loading" class="text-center py-20 text-white/50">加载中...</div>
    <div v-else-if="filteredOrders.length === 0" class="text-center py-20 text-white/50">暂无订单数据</div>
    
    <div v-else class="space-y-4">
      <div 
        v-for="order in filteredOrders" 
        :key="order.id" 
        class="bg-surface-card rounded-2xl p-4 md:p-5 border border-white/5 flex flex-col gap-4 hover:border-white/10 transition-colors"
      >
        <!-- 订单头部 -->
        <div class="flex justify-between items-center text-xs">
          <span class="text-white/40 font-mono">ID: {{ order.id }} &nbsp;|&nbsp; {{ new Date(order.created_at).toLocaleString() }}</span>
          <span class="font-bold tracking-wide" :class="statusColor(order.status)">{{ statusText(order.status, order) }}</span>
        </div>
        
        <!-- 商品信息 -->
        <div class="flex gap-4 items-center bg-surface-input/30 p-3 rounded-xl border border-white/5">
          <img 
            :src="order.product_image || 'https://via.placeholder.com/80?text=No+Image'" 
            class="w-16 h-16 md:w-20 md:h-20 rounded-xl object-cover bg-surface-input shadow-inner" 
            alt="商品图片" 
          />
          <div class="flex-1 flex flex-col justify-between">
            <h3 class="text-white/90 font-medium line-clamp-2 md:line-clamp-1 mb-2">{{ order.product_title }}</h3>
            <div class="flex justify-between items-end">
              <span class="text-red-500 font-bold text-lg"><span class="text-xs mr-0.5">¥</span>{{ (order.amount_cent / 100).toFixed(2) }}</span>
            </div>
          </div>
        </div>

        <!-- 动态操作栏 -->
        <div class="flex justify-end gap-3 pt-2">
          <!-- 如果当前正在为此订单确认 -->
          <template v-if="confirmingOrderId === order.id">
            <div class="flex-1 flex flex-col gap-2">
              <p class="text-xs text-white/50 text-center">⚠️ {{ confirmMessage }}</p>
              <div class="flex gap-3">
                <button @click="confirmingOrderId = null" class="btn-outline flex-1">取消</button>
                <button @click="executeAction()" :disabled="isActionLocked" class="btn-danger flex-1">
                  {{ isActionLocked ? '处理中...' : '确认执行' }}
                </button>
              </div>
            </div>
          </template>
          <template v-else>
            <!-- 绝对买家视角保护分支 -->
            <template v-if="activeTab === 'buy'">
              <button v-if="order.status === 'pending_payment'" @click="prepareAction(order.id, 'cancel', '确定放弃购买并取消该订单吗？')" class="btn-outline">取消订单</button>
              <button v-if="order.status === 'pending_payment'" @click="prepareAction(order.id, 'pay', '确认支付 ¥' + (order.amount_cent/100).toFixed(2) + ' ?')" class="btn-primary shadow-primary/20 shadow-lg border border-primary">立即付款</button>
              <button v-if="order.status === 'delivering'" @click="prepareAction(order.id, 'refund', '您确定未收到货或货物不符，要申请退款吗？')" class="btn-danger">验货不符申请退款</button>
              <button v-if="order.status === 'delivering'" @click="prepareAction(order.id, 'confirm', '确认收货后资金将立刻打入卖家账户，确认继续？')" class="btn-primary">确认收货</button>
            </template>
            
            <!-- 绝对卖家视角保护分支 -->
            <template v-else-if="activeTab === 'sell'">
              <button v-if="order.status === 'paid'" @click="prepareAction(order.id, 'deliver', '请确认您已经将物品送达或当面移交给了买家？')" class="btn-primary shadow-primary/20 shadow-lg border border-primary">我已发货 / 面交</button>
              <button v-if="order.status === 'refunding'" @click="prepareAction(order.id, 'agree_refund', '确认同意退款？订单资金将原路返回给买家。')" class="btn-danger">同意退款</button>
            </template>
          </template>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted } from 'vue'
import { useRouter } from 'vue-router'
import { api } from '../utils/api_client'
import { useUserStore } from '../store/user'

const router = useRouter()
const userStore = useUserStore()
const activeTab = ref('buy')
const orders = ref([])
const loading = ref(true)

// 内联确认状态
const confirmingOrderId = ref(null)
const confirmAction = ref('')
const confirmMessage = ref('')
const isActionLocked = ref(false)

const fetchOrders = async () => {
  loading.value = true
  try {
    const res = await api.get('/api/orders')
    orders.value = res.orders || []
  } catch (e) {
    window.__showToast?.(e.message || '获取订单历史失败')
  } finally {
    loading.value = false
  }
}

// 收到 WebSocket 推送时自动刷新订单列表
const onOrderStatusUpdate = () => {
  fetchOrders()
  // 同步刷新用户余额（确认收货后余额变化）
  api.get('/api/auth/me').then(res => {
    userStore.setUser({ token: userStore.token, ...res })
  }).catch(() => {})
}

onMounted(() => {
  if (!userStore.user) {
    api.get('/api/auth/me').then(res => {
      userStore.setUser({ token: userStore.token, ...res })
    })
  }
  fetchOrders()
  window.addEventListener('order-status-update', onOrderStatusUpdate)
})

onUnmounted(() => {
  window.removeEventListener('order-status-update', onOrderStatusUpdate)
})

const switchTab = (tab) => {
  activeTab.value = tab
  confirmingOrderId.value = null
}

const filteredOrders = computed(() => {
  if (!userStore.user) return []
  if (activeTab.value === 'buy') {
    return orders.value.filter(o => o.buyer_id === userStore.user.id)
  } else {
    return orders.value.filter(o => o.seller_id === userStore.user.id)
  }
})

const statusMap = {
  'pending_payment': { text_buyer: '等待付款(超时将作废)', text_seller: '等待买家付款', color: 'text-orange-400' },
  'paid': { text_buyer: '等待发货', text_seller: '待立刻发货', color: 'text-primary' },
  'delivering': { text_buyer: '待收货', text_seller: '已发货，待买家确认', color: 'text-blue-400' },
  'refunding': { text_buyer: '退款处理中', text_seller: '买家申请退款', color: 'text-red-400' },
  'refunded': { text_buyer: '已退款', text_seller: '资金已退回买家', color: 'text-white/40' },
  'completed': { text_buyer: '交易圆满完成', text_seller: '交易圆满完成', color: 'text-green-400' },
  'cancelled': { text_buyer: '订单已取消 / 失效', text_seller: '订单已取消 / 失效', color: 'text-white/40' }
}

const statusText = (status, order) => {
  const isBuyer = order.buyer_id === userStore.user?.id
  return isBuyer ? statusMap[status]?.text_buyer : statusMap[status]?.text_seller
}

const statusColor = (status) => {
  return statusMap[status]?.color || 'text-white/50'
}

// 第一步：展开内联确认面板
const prepareAction = (orderId, action, message) => {
  confirmingOrderId.value = orderId
  confirmAction.value = action
  confirmMessage.value = message
}

// 第二步：确认执行
const executeAction = async () => {
  if (isActionLocked.value) return
  
  const orderId = confirmingOrderId.value
  const action = confirmAction.value
  
  isActionLocked.value = true
  
  try {
    await api.post(`/api/orders/${orderId}/${action}`)
    window.__showToast('✅ 状态已流转完毕！')
    
    if (action === 'confirm' || action === 'pay' || action === 'agree_refund') {
      const me = await api.get('/api/auth/me')
      userStore.setUser({ token: userStore.token, ...me })
    }
    
    confirmingOrderId.value = null
    await fetchOrders()
  } catch (e) {
    window.__showToast('❌ 流转受阻: ' + (e.data?.detail || e.message))
  } finally {
    isActionLocked.value = false
  }
}

const logout = () => {
  userStore.clearUser()
  localStorage.removeItem('access_token')
  router.push('/login')
}
</script>

<style scoped>
.btn-primary {
  @apply px-5 py-2 rounded-xl bg-primary text-white text-sm font-bold tracking-wide hover:bg-primary-light transition-all active:scale-95;
}
.btn-danger {
  @apply px-5 py-2 rounded-xl bg-red-500/10 text-red-500 text-sm font-bold tracking-wide border border-red-500/30 hover:bg-red-500 hover:border-red-500 hover:text-white transition-all active:scale-95;
}
.btn-outline {
  @apply px-5 py-2 rounded-xl bg-transparent text-white/70 text-sm font-bold tracking-wide border border-white/20 hover:text-white hover:border-white/50 hover:bg-white/5 transition-all active:scale-95;
}
</style>
