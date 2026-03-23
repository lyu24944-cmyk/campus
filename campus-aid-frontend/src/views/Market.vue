<template>
  <div class="min-h-screen pb-20">
    <!-- 顶部固定导航栏 -->
    <header class="sticky top-0 z-50 bg-background/80 backdrop-blur-xl border-b border-white/5">
      <div class="max-w-7xl mx-auto px-4 h-16 flex items-center gap-4">
        <!-- Logo -->
        <div class="flex-shrink-0 font-bold text-xl bg-gradient-to-r from-primary-light to-accent bg-clip-text text-transparent cursor-pointer" @click="goHome">
          校猿二手
        </div>
        
        <!-- 宽大的搜索框 -->
        <div class="flex-1 max-w-2xl">
          <div class="relative group">
            <span class="absolute left-4 top-1/2 -translate-y-1/2 text-white/30 group-focus-within:text-primary transition-colors">
              🔍
            </span>
            <input
              type="text"
              v-model="searchKeyword"
              @input="onSearchInput"
              placeholder="搜索闲置商品 (例如：二手自行车、二手键盘)"
              class="w-full h-10 pl-10 pr-4 rounded-full bg-surface-input border border-white/5 
                     text-sm text-white placeholder-white/30 outline-none
                     focus:border-primary/50 focus:ring-1 focus:ring-primary/50 transition-all"
            />
          </div>
        </div>

        <!-- 个人资料 & 发布入口 -->
        <div class="flex-shrink-0 flex items-center gap-3">
          <button 
            @click="goPublish" 
            class="hidden md:flex items-center gap-1.5 px-4 h-10 rounded-full bg-primary/10 text-primary-light hover:bg-primary/20 transition-colors text-sm font-medium"
          >
            发布闲置
          </button>
          
          <button @click="goProfile" class="w-10 h-10 rounded-full bg-surface-input border border-white/5 flex items-center justify-center hover:border-white/20 transition-all">
            👤
          </button>
        </div>
      </div>
    </header>

    <!-- 主体内容瀑布流 -->
    <main class="max-w-7xl mx-auto px-4 py-6">
      <!-- 骨架屏 / Loading -->
      <div v-if="loading" class="text-center py-20 text-white/50">
        <div class="animate-spin text-4xl mb-4">🔄</div>
        <p>正在努力寻找商品...</p>
      </div>
      
      <!-- 无结果 -->
      <div v-else-if="products.length === 0" class="text-center py-20 text-white/50">
        <div class="text-6xl mb-4">📭</div>
        <p>未找到相关商品，换个关键词试试？</p>
      </div>

      <!-- 网格布局 -->
      <div v-else class="grid grid-cols-2 md:grid-cols-4 lg:grid-cols-5 gap-3 md:gap-4">
        <ProductCard
          v-for="item in products"
          :key="item.id"
          :product="item"
          @click="goDetail(item.id)"
        />
      </div>
      
      <!-- 加载更多提示 -->
      <div v-if="!loading && products.length > 0" class="text-center mt-10 text-xs text-white/30">
        <p v-if="hasMore" class="cursor-pointer hover:text-white/50" @click="loadMore">点击加载更多</p>
        <p v-else>别拉了，到底啦 ~</p>
      </div>
    </main>
    
    <!-- 移动端固定底部发布按钮 -->
    <button 
      @click="goPublish" 
      class="md:hidden fixed bottom-6 right-6 w-14 h-14 bg-gradient-to-tr from-primary to-accent rounded-full flex items-center justify-center text-2xl shadow-lg shadow-primary/30 active:scale-95 transition-transform z-50 text-white"
    >
      +
    </button>
  </div>
</template>

<script setup>
import { ref, onMounted, onUnmounted } from 'vue'
import { useRouter } from 'vue-router'
import { api } from '../utils/api_client'
import debounce from 'lodash/debounce'
import ProductCard from '../components/ProductCard.vue'

const router = useRouter()
const searchKeyword = ref('')
const products = ref([])
const loading = ref(true)
const page = ref(1)
const hasMore = ref(true)

// 加载函数
const fetchProducts = async (isLoadMore = false) => {
  if (!isLoadMore) {
    loading.value = true
    page.value = 1
  }
  
  try {
    const res = await api.get('/api/products', {
      keyword: searchKeyword.value || '',
      page: page.value,
      page_size: 20
    })
    
    if (isLoadMore) {
      products.value.push(...res.items)
    } else {
      products.value = res.items
    }
    
    hasMore.value = products.value.length < res.total
  } catch (err) {
    window.__showToast?.(err.message || '获取商品失败')
  } finally {
    loading.value = false
  }
}

// 收到 WebSocket 推送时自动刷新商品列表
const onTaskHallUpdate = () => {
  fetchProducts()
}

// 首次加载
onMounted(() => {
  fetchProducts()
  window.addEventListener('task-hall-update', onTaskHallUpdate)
})

// 防抖查询 500ms
const onSearchInput = debounce(() => {
  fetchProducts()
}, 500)

// 组件卸载时清理定时器，防止内存泄漏和路由跳转后执行状态修改
onUnmounted(() => {
  onSearchInput.cancel()
  window.removeEventListener('task-hall-update', onTaskHallUpdate)
})

// 加载更多
const loadMore = () => {
  if (hasMore.value && !loading.value) {
    page.value++
    fetchProducts(true)
  }
}

// 导航
const goHome = () => {
  searchKeyword.value = ''
  fetchProducts()
}
const goPublish = () => router.push('/publish')
const goProfile = () => router.push('/profile')
const goDetail = (id) => router.push(`/product/${id}`)
</script>
