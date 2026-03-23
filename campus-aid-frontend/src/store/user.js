import { defineStore } from 'pinia';

export const useUserStore = defineStore('user', {
  state: () => ({
    user: null,
    token: localStorage.getItem('access_token') || '',
  }),
  actions: {
    setUser(userInfo) {
      if (userInfo.token) {
        this.token = userInfo.token;
      }
      this.user = {
        id: userInfo.id,
        student_id: userInfo.student_id,
        nickname: userInfo.nickname,
        email: userInfo.email,
        credit_score: userInfo.credit_score,
        balance_cent: userInfo.balance_cent || 0,
      };
    },
    clearUser() {
      this.user = null;
      this.token = '';
    }
  }
});
