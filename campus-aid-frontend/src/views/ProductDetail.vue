<template>
  <div class="min-h-screen bg-background pb-24">
    <!-- Header -->
    <header class="sticky top-0 z-50 bg-background/80 backdrop-blur-xl border-b border-white/5">
      <div class="max-w-4xl mx-auto px-4 h-14 flex items-center">
        <button @click="goBack" class="text-white/70 hover:text-white flex items-center gap-2 transition-colors">
          <span class="text-xl">←</span> 返回
        </button>
      </div>
    </header>

    <main class="max-w-4xl mx-auto px-4 py-6">
      <div v-if="loading" class="text-center py-20 text-white/50">
        <div class="animate-spin text-4xl mb-4">⏳</div>
        <p>商品信息加载中...</p>
      </div>

      <div v-else-if="!product" class="text-center py-20 text-white/50">
        <div class="text-6xl mb-4">📭</div>
        <p>商品不存在或已被删除了</p>
      </div>

      <div v-else>
        <!-- 商品图 -->
        <div class="w-full aspect-square bg-surface-card rounded-3xl overflow-hidden border border-white/5 mb-6">
          <img 
            v-if="validImages.length > 0" 
            :src="activeImage" 
            class="w-full h-full object-cover" 
            alt="商品主图" 
          />
          <div v-else class="w-full h-full flex flex-col items-center justify-center text-white/20">
            <span class="text-6xl mb-4">📦</span>
            <span>卖家未上传图片</span>
          </div>
        </div>

        <!-- 小图列表 -->
        <div v-if="validImages.length > 1" class="flex gap-2 overflow-x-auto pb-2 mb-6">
          <img 
            v-for="(img, idx) in validImages" 
            :key="idx" 
            :src="img" 
            @click="activeImage = img"
            class="w-14 h-14 rounded-xl object-cover cursor-pointer border-2 transition-colors flex-shrink-0"
            :class="activeImage === img ? 'border-primary' : 'border-transparent opacity-60 hover:opacity-100'"
          />
        </div>

        <!-- 标签 -->
        <div class="flex items-center gap-2 mb-3">
          <span v-if="product.condition" class="bg-primary/20 text-primary-light px-2.5 py-1 rounded-md text-xs font-bold">{{ product.condition }}</span>
          <span v-if="product.category" class="bg-white/10 text-white/80 px-2.5 py-1 rounded-md text-xs font-medium">{{ product.category }}</span>
        </div>

        <!-- 标题 -->
        <h1 class="text-2xl font-bold text-white leading-snug mb-4">{{ product.title }}</h1>
        
        <!-- 价格 -->
        <div class="mb-6 flex items-baseline gap-2">
          <span class="text-red-500 font-bold text-3xl"><span class="text-lg">¥</span>{{ (product.price_cent / 100).toFixed(2) }}</span>
          <span class="text-white/40 text-sm ml-2">担保交易</span>
        </div>

        <!-- 描述 -->
        <div class="bg-surface-card rounded-2xl p-5 border border-white/5 mb-4">
          <h3 class="text-sm font-bold text-white/50 mb-3">商品详细描述</h3>
          <p class="text-white/80 leading-relaxed whitespace-pre-wrap">{{ product.description || '卖家很懒，什么都没写~' }}</p>
        </div>
        
        <div class="text-xs text-white/30 text-right font-mono mb-6">
          发布于: {{ new Date(product.created_at).toLocaleString() }}
        </div>
      </div>
    </main>

    <!-- 底部固定购买栏 -->
    <div v-if="product" class="fixed bottom-0 left-0 right-0 z-50 bg-background/95 backdrop-blur-xl border-t border-white/10 px-4 py-3 safe-bottom">
      <!-- ====== 卖家视角：自己的商品 ====== -->
      <template v-if="isSeller">
        <div v-if="!showOffShelfConfirm">
          <button
            @click="showOffShelfConfirm = true"
            :disabled="offShelving || product.status === 'off_shelf' || product.status === 'sold_out'"
            class="w-full py-3.5 rounded-2xl font-bold text-lg text-white shadow-xl transition-all active:scale-95 disabled:opacity-50 disabled:cursor-not-allowed"
            :class="product.status === 'off_shelf' ? 'bg-surface-input' : 'bg-gradient-to-r from-red-500 to-orange-500 shadow-red-500/30'"
          >
            <template v-if="product.status === 'off_shelf'">已下架</template>
            <template v-else-if="product.status === 'sold_out'">已售出</template>
            <template v-else>🗑️ 下架此商品</template>
          </button>
        </div>
        <div v-else class="space-y-2">
          <p class="text-center text-white/60 text-xs mb-2">⚠️ 下架后商品将从大厅消失，如有待付款订单将自动取消</p>
          <div class="flex gap-3">
            <button @click="showOffShelfConfirm = false" class="flex-1 py-3 rounded-2xl font-semibold text-white/70 bg-surface-input border border-white/10 active:scale-95 transition-all">
              再想想
            </button>
            <button @click="confirmOffShelf" :disabled="offShelving" class="flex-1 py-3 rounded-2xl font-bold text-white bg-gradient-to-r from-red-500 to-red-700 shadow-lg shadow-red-500/30 active:scale-95 transition-all disabled:opacity-50">
              {{ offShelving ? '处理中...' : '✅ 确认下架' }}
            </button>
          </div>
        </div>
      </template>

      <!-- ====== 买家视角：别人的商品 ====== -->
      <template v-else>
        <div v-if="!showConfirm">
          <button 
            @click="onBuyClick" 
            :disabled="purchasing || product.status !== 'on_sale'"
            class="w-full py-3.5 rounded-2xl font-bold text-lg text-white shadow-xl transition-all active:scale-95 disabled:opacity-50 disabled:cursor-not-allowed disabled:active:scale-100"
            :class="product.status !== 'on_sale' ? 'bg-surface-input' : 'bg-gradient-to-r from-primary to-accent shadow-primary/30'"
          >
            <template v-if="purchasing">
              <span class="animate-pulse">抢单中...</span>
            </template>
            <template v-else-if="product.status !== 'on_sale'">
              {{ productStatusText }}
            </template>
            <template v-else>
              💰 立即抢购 · ¥{{ (product.price_cent / 100).toFixed(2) }}
            </template>
          </button>
        </div>
        <div v-else class="space-y-2">
          <p class="text-center text-white/60 text-xs mb-2">⚠️ 抢购成功后将锁定商品，15分钟内请完成付款</p>
          <div class="flex gap-3">
            <button @click="showConfirm = false" class="flex-1 py-3 rounded-2xl font-semibold text-white/70 bg-surface-input border border-white/10 active:scale-95 transition-all">
              再想想
            </button>
            <button @click="confirmPurchase" :disabled="purchasing" class="flex-1 py-3 rounded-2xl font-bold text-white bg-gradient-to-r from-red-500 to-orange-500 shadow-lg shadow-red-500/30 active:scale-95 transition-all disabled:opacity-50">
              {{ purchasing ? '处理中...' : '✅ 确认抢购' }}
            </button>
          </div>
        </div>
      </template>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { api } from '../utils/api_client'
import { useUserStore } from '../store/user'

const route = useRoute()
const router = useRouter()
const userStore = useUserStore()

const productId = route.params.id
const product = ref(null)
const loading = ref(true)
const purchasing = ref(false)
const showConfirm = ref(false)
const showOffShelfConfirm = ref(false)
const offShelving = ref(false)

const activeImage = ref('')

const validImages = computed(() => {
  if (!product.value?.images || !Array.isArray(product.value.images)) return []
  return product.value.images
})

const currentUserId = computed(() => userStore.user?.id)
const isSeller = computed(() => product.value?.seller_id === currentUserId.value)

const productStatusText = computed(() => {
  if (!product.value) return ''
  const map = {
    'locked': '哎呀，别人正在付款中...',
    'sold_out': '商品已被买走了~',
    'off_shelf': '商品已下架',
  }
  return map[product.value.status] || product.value.status
})

const fetchProduct = async () => {
  loading.value = true
  try {
    product.value = await api.get(`/api/products/${productId}`)
    if (validImages.value.length > 0) {
      activeImage.value = validImages.value[0]
    }
  } catch (err) {
    window.__showToast?.(err.message || '获取商品详情失败')
  } finally {
    loading.value = false
  }
}

onMounted(async () => {
  if (!userStore.user) {
    try {
      const res = await api.get('/api/auth/me')
      userStore.setUser(res)
    } catch {}
  }
  fetchProduct()
})

// 第一次点击：展开确认面板
const onBuyClick = () => {
  showConfirm.value = true
}

// 第二次点击：真正执行抢购
const confirmPurchase = async () => {
  purchasing.value = true
  try {
    await api.post(`/api/products/${productId}/purchase`)
    window.__showToast("✅ 抢单成功！正在跳转到付款页...")
    
    setTimeout(() => {
      router.push('/profile')
    }, 600)
    
  } catch (e) {
    window.__showToast(e.data?.detail || e.message || "抢购失败")
    showConfirm.value = false
    await fetchProduct()
  } finally {
    purchasing.value = false
  }
}

// 卖家下架商品
const confirmOffShelf = async () => {
  offShelving.value = true
  try {
    await api.post(`/api/products/${productId}/off_shelf`)
    window.__showToast("✅ 商品已成功下架！")
    showOffShelfConfirm.value = false
    await fetchProduct()
  } catch (e) {
    window.__showToast(e.data?.detail || e.message || "下架失败")
  } finally {
    offShelving.value = false
  }
}

const goBack = () => {
  router.push('/')
}
</script>

<style scoped>
.safe-bottom {
  padding-bottom: max(12px, env(safe-area-inset-bottom));
}
</style>
