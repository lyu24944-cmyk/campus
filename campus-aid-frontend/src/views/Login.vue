<template>
  <div class="min-h-screen flex flex-col items-center justify-center px-6">
    <!-- Logo -->
    <div class="mb-8 text-center">
      <div class="text-5xl mb-3">🤝</div>
      <h1 class="text-2xl font-bold bg-gradient-to-r from-primary-light to-accent bg-clip-text text-transparent">
        校园互助
      </h1>
      <p class="text-white/40 text-sm mt-1">快递代拿 · 跑腿帮忙</p>
    </div>

    <!-- 登录卡片 -->
    <form
      @submit.prevent="handleLogin"
      class="w-full max-w-sm bg-surface-card rounded-2xl p-6 shadow-2xl space-y-4"
    >
      <!-- 学号 -->
      <div>
        <label class="text-xs text-white/50 mb-1 block">学号</label>
        <input
          v-model="studentId"
          type="text"
          maxlength="30"
          placeholder="请输入学号"
          class="w-full px-4 py-3 rounded-xl bg-surface-input text-white placeholder-white/30
                 outline-none focus:ring-2 focus:ring-primary transition"
        />
      </div>

      <!-- 密码 -->
      <div>
        <label class="text-xs text-white/50 mb-1 block">密码</label>
        <input
          v-model="password"
          type="password"
          maxlength="64"
          placeholder="请输入密码"
          class="w-full px-4 py-3 rounded-xl bg-surface-input text-white placeholder-white/30
                 outline-none focus:ring-2 focus:ring-primary transition"
        />
      </div>

      <!-- 登录按钮 -->
      <button
        type="submit"
        :disabled="loading"
        class="w-full py-3.5 rounded-xl font-semibold text-white
               bg-gradient-to-r from-primary to-primary-dark
               hover:from-primary-dark hover:to-primary
               active:scale-[0.98] transition-all duration-200
               disabled:opacity-50 disabled:cursor-not-allowed
               shadow-lg shadow-primary/30"
      >
        {{ loading ? '登录中...' : '登录' }}
      </button>

      <!-- 底部链接 -->
      <div class="flex justify-between text-xs">
        <router-link to="/register" class="text-primary-light hover:underline">
          还没账号？去注册
        </router-link>
        <router-link to="/forgot-password" class="text-white/40 hover:text-white/60">
          忘记密码
        </router-link>
      </div>
    </form>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue';
import { useRouter } from 'vue-router';
import { api, setToken, getToken } from '../utils/api_client';
import { useUserStore } from '../store/user';

const router = useRouter();
const userStore = useUserStore();
const studentId = ref('');
const password = ref('');
const loading = ref(false);

// ── 已登录自动跳转 ──
onMounted(() => {
  if (getToken()) {
    router.push('/');
  }
});

async function handleLogin() {
  if (!studentId.value.trim()) return window.__showToast?.('请输入学号');
  if (!password.value) return window.__showToast?.('请输入密码');

  loading.value = true;
  try {
    const data = await api.post('/api/auth/login', {
      student_id: studentId.value.trim(),
      password: password.value,
    });
    setToken(data.access_token);
    
    // Fetch and store user info
    const userInfo = await api.get('/api/auth/me');
    userStore.setUser(userInfo);
    
    window.__showToast?.('登录成功 🎉');
    router.push('/');
  } catch (err) {
    window.__showToast?.(err.data?.detail || err.message || '登录失败');
  } finally {
    loading.value = false;
  }
}
</script>
