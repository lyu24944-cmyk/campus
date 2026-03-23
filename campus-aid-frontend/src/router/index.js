import { createRouter, createWebHistory } from 'vue-router';
import { getToken } from '../utils/api_client';

const routes = [
  {
    path: '/login',
    name: 'Login',
    component: () => import('../views/Login.vue'),
    meta: { guest: true },
  },
  {
    path: '/register',
    name: 'Register',
    component: () => import('../views/Register.vue'),
    meta: { guest: true },
  },
  {
    path: '/forgot-password',
    name: 'ForgotPassword',
    component: () => import('../views/ForgotPassword.vue'),
    meta: { guest: true },
  },
  {
    path: '/',
    name: 'Market',
    component: () => import('../views/Market.vue'),
  },
  {
    path: '/publish',
    name: 'Publish',
    component: () => import('../views/Publish.vue'),
  },
  {
    path: '/profile',
    name: 'Profile',
    component: () => import('../views/Profile.vue'),
  },
  {
    path: '/product/:id',
    name: 'ProductDetail',
    component: () => import('../views/ProductDetail.vue'),
  },
  {
    path: '/order/:orderId',
    name: 'OrderDetail',
    component: () => import('../views/OrderDetail.vue'),
  },
  // ── 兜底路由：任何未匹配的路径重定向到首页 ──
  {
    path: '/:pathMatch(.*)*',
    redirect: '/',
  },
];

const router = createRouter({
  history: createWebHistory(),
  routes,
});

// ══════════════════════════════════════════════════════
// 路由守卫：无 token 访问受保护页 → 跳登录页
// ══════════════════════════════════════════════════════
router.beforeEach((to) => {
  const hasToken = getToken();

  // 无 token 访问受保护页 → 跳登录
  if (!to.meta.guest && !hasToken) {
    return { name: 'Login' };
  }
});

export default router;
