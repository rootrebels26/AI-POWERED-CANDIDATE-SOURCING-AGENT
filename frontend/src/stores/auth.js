import { defineStore } from 'pinia'
import api from '../api/client'

export const useAuthStore = defineStore('auth', {
  state: () => ({
    token: localStorage.getItem('nitya_token') || '',
    user: JSON.parse(localStorage.getItem('nitya_user') || 'null'),
  }),
  getters: {
    isAuthenticated: (state) => Boolean(state.token),
    isAdmin: (state) => state.user?.role === 'admin',
    canEdit: (state) => ['admin', 'recruiter'].includes(state.user?.role),
  },
  actions: {
    async login(email, password) {
      const { data } = await api.post('/auth/login', { email, password })
      this.token = data.access_token
      this.user = data.user
      localStorage.setItem('nitya_token', data.access_token)
      localStorage.setItem('nitya_user', JSON.stringify(data.user))
      return data
    },
    async register(payload) {
      const { data } = await api.post('/auth/register', payload)
      this.token = data.access_token
      this.user = data.user
      localStorage.setItem('nitya_token', data.access_token)
      localStorage.setItem('nitya_user', JSON.stringify(data.user))
      return data
    },
    async fetchMe() {
      const { data } = await api.get('/auth/me')
      this.user = data
      localStorage.setItem('nitya_user', JSON.stringify(data))
      return data
    },
    logout() {
      this.token = ''
      this.user = null
      localStorage.removeItem('nitya_token')
      localStorage.removeItem('nitya_user')
    },
  },
})
