<template>
  <div>
    <h5 class="fw-bold mb-1">Excel & CSV Export</h5>
    <p class="small text-muted mb-3">Download formatted 7-worksheet Excel (.xlsx) or CSV workbooks at zero API cost.</p>

    <div class="card p-4">
      <div class="row g-3 mb-3">
        <div class="col-md-4">
          <label class="form-label small">Category</label>
          <select v-model="filters.category" class="form-select form-select-sm">
            <option value="">All Categories</option>
            <option value="Data Analyst">Data Analyst</option>
            <option value="Data Engineer">Data Engineer</option>
          </select>
        </div>
        <div class="col-md-4">
          <label class="form-label small">Minimum Match Score</label>
          <input v-model.number="filters.min_score" type="number" min="0" max="100" class="form-control form-control-sm" placeholder="e.g. 70" />
        </div>
        <div class="col-md-4 d-flex align-items-end">
          <div class="form-check">
            <input id="exShort" v-model="filters.shortlisted_only" class="form-check-input" type="checkbox" />
            <label class="form-check-label small" for="exShort">Shortlisted Only</label>
          </div>
        </div>
      </div>

      <div class="d-flex gap-2">
        <button class="btn btn-primary btn-sm" @click="download('excel', 'nitya_cloudtech_candidates.xlsx')">
          <i class="bi bi-file-earmark-excel me-1"></i>Download Excel (.xlsx)
        </button>
        <button class="btn btn-outline-primary btn-sm" @click="download('csv', 'nitya_cloudtech_candidates.csv')">
          <i class="bi bi-filetype-csv me-1"></i>Download CSV
        </button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { reactive } from 'vue'
import api from '../api/client'

const filters = reactive({
  category: '',
  min_score: null,
  shortlisted_only: false,
})

async function download(type, filename) {
  const payload = {
    category: filters.category || null,
    min_score: filters.min_score || null,
    shortlisted_only: filters.shortlisted_only,
  }
  const resp = await api.post(`/export/${type}`, payload, { responseType: 'blob' })
  const url = window.URL.createObjectURL(new Blob([resp.data]))
  const a = document.createElement('a')
  a.href = url
  a.download = filename
  a.click()
  window.URL.revokeObjectURL(url)
}
</script>
