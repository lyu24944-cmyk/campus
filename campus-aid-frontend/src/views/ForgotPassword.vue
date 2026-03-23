<template>
  <div class="min-h-screen flex flex-col items-center justify-center px-6">
    <div class="mb-6 text-center">
      <div class="text-4xl mb-2">🔐</div>
      <h1 class="text-xl font-bold text-white">找回密码</h1>
    </div>

    <form
      @submit.prevent="currentStep === 1 ? sendCode() : resetPassword()"
      class="w-full max-w-sm bg-surface-card rounded-2xl p-6 shadow-2xl space-y-4"
    >
      <!-- Step 1: 输入邮箱 + 发送验证码 -->
      <template v-if="currentStep === 1">
        <div>
          <label class="text-xs text-white/50 mb-1 block">注册时绑定的邮箱</label>
          <input
            v-model="email"
            type="email"
            placeholder="your@email.com"
            class="w-full px-4 py-3 rounded-xl bg-surface-input text-white placeholder-white/30
                   outline-none focus:ring-2 focus:ring-primary transition"
          />
        </div>

        <button
          type="submit"
          :disabled="loading"
          class="w-full py-3.5 rounded-xl font-semibold text-white
                 bg-gradient-to-r from-primary to-primary-dark
                 active:scale-[0.98] transition-all duration-200
                 disabled:opacity-50 shadow-lg shadow-primary/30"
        >
          {{ loading ? '发送中...' : '📧 发送验证码' }}
        </button>
      </template>

      <!-- Step 2: 输入验证码 + 新密码 -->
      <template v-else>
        <p class="text-sm text-white/50 text-center">验证码已发送至 {{ email }}</p>

        <div>
          <label class="text-xs text-white/50 mb-1 block">验证码</label>
          <input
            v-model="code"
            type="text"
            maxlength="6"
            placeholder="6 位验证码"
            class="w-full px-4 py-3 rounded-xl bg-surface-input text-white placeholder-white/30
                   outline-none focus:ring-2 focus:ring-primary transition"
          />
        </div>

        <div>
          <label class="text-xs text-white/50 mb-1 block">新密码</label>
          <input
            v-model="newPassword"
            type="password"
            maxlength="64"
            placeholder="至少 6 位"
            class="w-full px-4 py-3 rounded-xl bg-surface-input text-white placeholder-white/30
                   outline-none focus:ring-2 focus:ring-primary transition"
          />
        </div>

        <button
          type="submit"
          :disabled="loading"
          class="w-full py-3.5 rounded-xl font-semibold text-white
                 bg-gradient-to-r from-accent-dark to-accent
                 active:scale-[0.98] transition-all duration-200
                 disabled:opacity-50 shadow-lg shadow-accent/30"
        >
          {{ loading ? '重置中...' : '🔑 重置密码' }}
        </button>
      </template>

      <div class="text-center text-xs">
        <router-link to="/login" class="text-primary-light hover:underline">
          返回登录
        </router-link>
      </div>
    </form>
  </div>
</template>

<script setup>
import { ref } from 'vue';
import { useRouter } from 'vue-router';
import { api } from '../utils/api_client';

const router = useRouter();
const currentStep = ref(1);
const email = ref('');
const code = ref('');
const newPassword = ref('');
const loading = ref(false);

async function sendCode() {
  if (!email.value.trim()) return window.__showToast?.('请输入邮箱');

  loading.value = true;
  try {
    await api.post('/api/auth/forgot-password', { email: email.value });
    window.__showToast?.('验证码已发送，请查看邮箱');
    currentStep.value = 2;
  } catch (err) {
    window.__showToast?.(err.data?.detail || '发送失败');
  } finally {
    loading.value = false;
  }
}

async function resetPassword() {
  if (code.value.length !== 6) return window.__showToast?.('请输入 6 位验证码');
  if (newPassword.value.length < 6) return window.__showToast?.('密码至少 6 位');

  loading.value = true;
  try {
    await api.post('/api/auth/reset-password', {
      email: email.value,
      code: code.value,
      new_password: newPassword.value,
    });
    window.__showToast?.('密码重置成功 🎉');
    router.replace({ name: 'Login' });
  } catch (err) {
    window.__showToast?.(err.data?.detail || '重置失败');
  } finally {
    loading.value = false;
  }
}
</script>
