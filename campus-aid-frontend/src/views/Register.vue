<template>
  <div class="min-h-screen flex flex-col items-center justify-center px-6">
    <div class="mb-6 text-center">
      <div class="text-4xl mb-2">📝</div>
      <h1 class="text-xl font-bold text-white">注册新账号</h1>
    </div>

    <form
      @submit.prevent="handleRegister"
      class="w-full max-w-sm bg-surface-card rounded-2xl p-6 shadow-2xl space-y-4"
    >
      <!-- 学号 -->
      <div>
        <label class="text-xs text-white/50 mb-1 block">学号 *</label>
        <input
          v-model="form.student_id"
          type="text"
          maxlength="30"
          placeholder="如 2024010101"
          class="w-full px-4 py-3 rounded-xl bg-surface-input text-white placeholder-white/30
                 outline-none focus:ring-2 focus:ring-primary transition"
        />
      </div>

      <!-- 昵称 -->
      <div>
        <label class="text-xs text-white/50 mb-1 block">昵称</label>
        <input
          v-model="form.nickname"
          type="text"
          maxlength="50"
          placeholder="给自己取个名字"
          class="w-full px-4 py-3 rounded-xl bg-surface-input text-white placeholder-white/30
                 outline-none focus:ring-2 focus:ring-primary transition"
        />
      </div>

      <!-- 密码 -->
      <div>
        <label class="text-xs text-white/50 mb-1 block">密码 *</label>
        <input
          v-model="form.password"
          type="password"
          maxlength="64"
          placeholder="至少 6 位"
          class="w-full px-4 py-3 rounded-xl bg-surface-input text-white placeholder-white/30
                 outline-none focus:ring-2 focus:ring-primary transition"
        />
      </div>

      <!-- 确认密码 -->
      <div>
        <label class="text-xs text-white/50 mb-1 block">确认密码 *</label>
        <input
          v-model="confirmPassword"
          type="password"
          maxlength="64"
          placeholder="再输入一次密码"
          class="w-full px-4 py-3 rounded-xl bg-surface-input text-white placeholder-white/30
                 outline-none focus:ring-2 focus:ring-primary transition"
        />
      </div>

      <!-- 邮箱（可选）-->
      <div>
        <label class="text-xs text-white/50 mb-1 block">邮箱（选填，用于找回密码）</label>
        <input
          v-model="form.email"
          type="email"
          maxlength="100"
          placeholder="your@email.com"
          class="w-full px-4 py-3 rounded-xl bg-surface-input text-white placeholder-white/30
                 outline-none focus:ring-2 focus:ring-primary transition"
        />
      </div>

      <!-- 注册按钮 -->
      <button
        type="submit"
        :disabled="loading"
        class="w-full py-3.5 rounded-xl font-semibold text-white
               bg-gradient-to-r from-accent-dark to-accent
               active:scale-[0.98] transition-all duration-200
               disabled:opacity-50 disabled:cursor-not-allowed
               shadow-lg shadow-accent/30"
      >
        {{ loading ? '注册中...' : '🚀 注册' }}
      </button>

      <div class="text-center text-xs">
        <router-link to="/login" class="text-primary-light hover:underline">
          已有账号？去登录
        </router-link>
      </div>
    </form>
  </div>
</template>

<script setup>
import { ref, reactive } from 'vue';
import { useRouter } from 'vue-router';
import { api, setToken } from '../utils/api_client';

const router = useRouter();
const loading = ref(false);
const confirmPassword = ref('');
const form = reactive({
  student_id: '',
  nickname: '',
  password: '',
  email: '',
});

async function handleRegister() {
  if (!form.student_id.trim()) return window.__showToast?.('请输入学号');
  if (form.password.length < 6) return window.__showToast?.('密码至少 6 位');
  if (form.password !== confirmPassword.value) return window.__showToast?.('两次密码不一致');

  loading.value = true;
  try {
    const payload = { ...form };
    if (!payload.email) delete payload.email;
    if (!payload.nickname) payload.nickname = '新用户';

    const data = await api.post('/api/auth/register', payload);
    setToken(data.access_token);
    window.__showToast?.('注册成功 🎉');
    router.push('/');
  } catch (err) {
    window.__showToast?.(err.data?.detail || err.message || '注册失败');
  } finally {
    loading.value = false;
  }
}
</script>
