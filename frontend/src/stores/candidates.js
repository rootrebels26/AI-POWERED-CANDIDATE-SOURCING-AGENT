import { defineStore } from 'pinia'
import api from '../api/client'

export const useCandidateStore = defineStore('candidates', {
  state: () => ({
    items: [],
    total: 0,
    page: 1,
    pageSize: 20,
    totalPages: 1,
    loading: false,
    error: null,
  }),
  actions: {
    async fetchCandidates(params = {}) {
      this.loading = true
      this.error = null
      try {
        const { data } = await api.get('/candidates', { params })
        this.items = data.items
        this.total = data.total
        this.page = data.page
        this.pageSize = data.page_size
        this.totalPages = data.total_pages
      } catch (err) {
        this.error = err.response?.data?.detail || 'Failed to load candidates'
      } finally {
        this.loading = false
      }
    },
  },
})
