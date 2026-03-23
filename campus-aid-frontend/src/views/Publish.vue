<template>
  <div class="max-w-3xl mx-auto px-4 py-8 min-h-screen">
    <div class="flex items-center gap-3 mb-8">
      <button @click="$router.push('/')" class="text-white/50 hover:text-white transition-colors">
        ← 返回
      </button>
      <h1 class="text-2xl font-bold text-white">发布闲置商品</h1>
    </div>

    <form @submit.prevent="submitForm" class="space-y-6 bg-surface-card p-6 rounded-2xl border border-white/5">
      <!-- 图片拖拽上传区 -->
      <div>
        <label class="block text-sm font-medium text-white/70 mb-2">商品图片 (最多4张)</label>
        
        <div 
          class="grid grid-cols-2 sm:grid-cols-4 gap-4"
        >
          <!-- 预览图 -->
          <div 
            v-for="(img, idx) in imagePreviews" 
            :key="idx"
            class="aspect-square rounded-xl overflow-hidden relative group"
          >
            <img :src="img.url" class="w-full h-full object-cover" />
            <button 
              type="button"
              @click.stop="removeImage(idx)" 
              class="absolute top-1 right-1 bg-black/60 text-white rounded-full w-6 h-6 flex items-center justify-center opacity-0 group-hover:opacity-100 transition-opacity"
            >×</button>
          </div>

          <!-- 上传虚线框 -->
          <div 
            v-if="imagePreviews.length < 4"
            class="aspect-square rounded-xl border-2 border-dashed border-white/20 hover:border-primary/50 hover:bg-white/5 transition-all flex flex-col items-center justify-center cursor-pointer text-white/40"
            @click="$refs.fileInput.click()"
            @dragover.prevent="isDragging = true"
            @dragleave.prevent="isDragging = false"
            @drop.prevent="onDrop"
            :class="{ 'border-primary bg-primary/10 text-primary': isDragging }"
          >
            <span class="text-2xl mb-1">📸</span>
            <span class="text-xs">点击或拖拽上传</span>
          </div>
        </div>
        <input 
          type="file" 
          ref="fileInput" 
          hidden 
          multiple 
          accept="image/*" 
          @change="onFileSelect"
        />
      </div>

      <!-- 商品信息 -->
      <div class="space-y-4">
        <div>
          <label class="block text-xs text-white/50 mb-1">商品标题</label>
          <input required v-model="form.title" maxlength="100" class="form-input" placeholder="例如：9新 罗技 G502 鼠标" />
        </div>

        <div>
          <label class="block text-xs text-white/50 mb-1">详细描述</label>
          <textarea v-model="form.description" rows="4" class="form-input resize-none" placeholder="描述一下商品的使用情况、购买时间等..."></textarea>
        </div>

        <div class="grid grid-cols-2 gap-4">
          <div>
            <label class="block text-xs text-white/50 mb-1">转手价 (元)</label>
            <input required v-model.number="form.price_yuan" type="number" min="0" step="0.01" class="form-input" placeholder="0.00" />
          </div>
          <div>
            <label class="block text-xs text-white/50 mb-1">分类</label>
            <select required v-model="form.category" class="form-input">
              <option value="电子产品">电子产品</option>
              <option value="书籍资料">书籍资料</option>
              <option value="生活用品">生活用品</option>
              <option value="交通代步">交通代步</option>
              <option value="其他闲置">其他闲置</option>
            </select>
          </div>
        </div>

        <div class="grid grid-cols-2 gap-4">
          <div>
            <label class="block text-xs text-white/50 mb-1">成色</label>
            <input v-model="form.condition" class="form-input" placeholder="例如：9成新、仅拆封" />
          </div>
          <div>
            <label class="block text-xs text-white/50 mb-1">交易地点</label>
            <input v-model="form.exchange_location" class="form-input" placeholder="例如：北区一食堂门口" />
          </div>
        </div>
      </div>

      <!-- 提交按钮 -->
      <button 
        type="submit" 
        :disabled="isSubmitting"
        class="w-full mt-6 bg-gradient-to-r from-primary to-primary-dark hover:from-primary-light hover:to-primary text-white py-3.5 rounded-xl disabled:opacity-50 transition-all font-medium text-lg"
      >
        {{ isSubmitting ? '图片上传与发布中...' : '确认发布' }}
      </button>
    </form>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted, onUnmounted } from 'vue'
import { useRouter } from 'vue-router'
import { api } from '../utils/api_client'

const router = useRouter()
const fileInput = ref(null)

const form = reactive({
  title: '',
  description: '',
  price_yuan: '',
  category: '电子产品',
  condition: '',
  exchange_location: ''
})

const isDragging = ref(false)
const isSubmitting = ref(false)

// 包含 { file: File, url: string(用于预览), viewUrl: string(上传后产生) }
const imagePreviews = ref([])

// ── 全局防御：防止用户手滑把图片拖拽到网页空白处导致浏览器直接打开图片覆盖当前应用 ──
const preventGlobalDrop = (e) => {
  e.preventDefault()
  e.stopPropagation()
}

onMounted(() => {
  window.addEventListener('dragover', preventGlobalDrop)
  window.addEventListener('drop', preventGlobalDrop)
})

onUnmounted(() => {
  window.removeEventListener('dragover', preventGlobalDrop)
  window.removeEventListener('drop', preventGlobalDrop)
  // 清理临时 URL 防止内存泄漏
  imagePreviews.value.forEach(img => {
    if (img.url) URL.revokeObjectURL(img.url)
  })
})

const handleFiles = (filesList) => {
  const allowed = Array.from(filesList).filter(f => f.type.startsWith('image/'))
  const remain = 4 - imagePreviews.value.length
  const toAdd = allowed.slice(0, remain)
  
  toAdd.forEach(file => {
    imagePreviews.value.push({
      file,
      url: URL.createObjectURL(file), // 本地预览
      viewUrl: null // 尚未上传 OSS
    })
  })
}

const onDrop = (e) => {
  isDragging.value = false
  if (e.dataTransfer.files) handleFiles(e.dataTransfer.files)
}

const onFileSelect = (e) => {
  if (e.target.files) handleFiles(e.target.files)
  e.target.value = null 
}

const removeImage = (idx) => {
  URL.revokeObjectURL(imagePreviews.value[idx].url)
  imagePreviews.value.splice(idx, 1)
}

// ── 安全与性能双重强化的并发极限直传 ──
const uploadImages = async () => {
  const tasks = imagePreviews.value.map(async (imgObj) => {
    // 【网络容错】如果上次上传有失败的图，重试时直接跳过已经上传成功并拿到 viewUrl 的图，节省带宽！
    if (imgObj.viewUrl) return imgObj.viewUrl
    
    try {
      const extMatch = imgObj.file.name.match(/\.([^.]+)$/)
      const ext = extMatch ? extMatch[1] : 'jpg'
      
      const { upload_url, view_url, content_type } = await api.get('/api/upload/presigned-url', { file_ext: ext })
      
      const response = await fetch(upload_url, {
        method: 'PUT',
        headers: { 'Content-Type': content_type || imgObj.file.type || 'application/octet-stream' },
        body: imgObj.file,
      })
      
      if (!response.ok) throw new Error(`HTTP ${response.status}`)
      
      imgObj.viewUrl = view_url
      return view_url
    } catch (e) {
      console.error('单图直传故障:', e)
      // 抛出错误以阻断整个表单的提交，但保留状态供用户安全重试
      throw new Error('部分图片直传网络波动，请点击再次尝试')
    }
  })
  
  return await Promise.all(tasks)
}

const submitForm = async () => {
  if (!form.title || !form.price_yuan) {
    return window.__showToast?.('标题和价格必填')
  }

  isSubmitting.value = true
  try {
    const finalImageUrls = await uploadImages()
    
    const payload = {
      title: form.title,
      description: form.description,
      price_cent: Math.round(form.price_yuan * 100),
      category: form.category,
      condition: form.condition || null,
      exchange_location: form.exchange_location || null,
      images: finalImageUrls
    }
    
    await api.post('/api/products', payload)
    window.__showToast?.('商品发布成功！🎉')
    router.push('/')
  } catch (err) {
    window.__showToast?.(err.message || '发布失败')
  } finally {
    isSubmitting.value = false
  }
}
</script>

<style scoped>
.form-input {
  @apply w-full px-4 py-3 rounded-xl bg-surface-input text-white placeholder-white/30 outline-none focus:ring-2 focus:ring-primary transition-all border border-transparent focus:border-primary/30;
}
</style>
