<template>
  <div 
    class="bg-surface-card rounded-2xl overflow-hidden cursor-pointer hover:-translate-y-1 hover:shadow-lg transition-all border border-white/5"
    @click="$emit('click')"
  >
    <!-- 首图区域 -->
    <div class="w-full aspect-square bg-surface-input relative overflow-hidden">
      <img
        v-if="Array.isArray(product.images) && product.images.length > 0 && product.images[0]"
        :src="product.images[0]"
        alt="封面图"
        class="w-full h-full object-cover"
      />
      <!-- 无图占位 -->
      <div v-else class="w-full h-full flex items-center justify-center text-white/20">
        <span class="text-4xl">📦</span>
      </div>
      
      <!-- 成色标签（若有） -->
      <div v-if="product.condition" class="absolute top-2 left-2 bg-black/60 backdrop-blur-md px-2 py-1 rounded-md text-xs font-medium text-white/90">
        {{ product.condition }}
      </div>
    </div>

    <!-- 详情区域 -->
    <div class="p-3">
      <!-- 标题 -->
      <h3 class="text-white/90 font-medium text-sm leading-snug line-clamp-2 mb-2 min-h-[40px]" :title="product.title">
        {{ product.title }}
      </h3>
      
      <!-- 价格及保障 -->
      <div class="flex items-center justify-between">
        <div class="text-red-500 font-bold">
          <span class="text-xs">¥</span>
          <span class="text-lg">{{ (product.price_cent / 100).toFixed(2) }}</span>
        </div>
        <div class="text-xs text-white/40">
          担保交易
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
defineProps({
  product: {
    type: Object,
    required: true,
  }
});
defineEmits(['click'])
</script>
