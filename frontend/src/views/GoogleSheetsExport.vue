<template>
  <div>
    <h5 class="fw-bold mb-1">Google Sheets Export</h5>
    <p class="small text-muted mb-3">Export candidates to <strong>NITYA CLOUDTECH — CANDIDATE DATABASE</strong> across 7 category worksheets.</p>

    <div class="card p-4">
      <div class="row g-3 mb-3">
        <div class="col-md-4">
          <label class="form-label small">Category Filter</label>
          <select v-model="filters.category" class="form-select form-select-sm">
            <option value="">All Categories</option>
            <option value="Data Analyst">Data Analyst</option>
            <option value="Data Engineer">Data Engineer</option>
          </select>
        </div>
        <div class="col-md-4">
          <label class="form-label small">Existing Spreadsheet ID (optional)</label>
          <input v-model="filters.spreadsheet_id" class="form-control form-control-sm" placeholder="Leave blank to create/reuse default" />
        </div>
        <div class="col-md-4 d-flex align-items-end">
          <div class="form-check">
            <input id="gsShort" v-model="filters.shortlisted_only" class="form-check-input" type="checkbox" />
            <label class="form-check-label small" for="gsShort">Shortlisted Candidates Only</label>
          </div>
        </div>
      </div>

      <button class="btn btn-primary btn-sm align-self-start" :disabled="exporting" @click="runExport">
        <i class="bi bi-table me-1"></i>{{ exporting ? 'Exporting to Google Sheets...' : 'Export to Google Sheets' }}
      </button>

      <div v-if="error" class="alert alert-warning mt-3 small mb-0">
        {{ error }} <router-link to="/integrations">Configure Google OAuth →</router-link>
      </div>
      <div v-if="result" class="alert alert-success mt-3 small mb-0">
        Export completed! <a :href="result.spreadsheet_url" target="_blank" class="fw-bold">Open Spreadsheet →</a>
      </div>
    </div>
  </div>
</template>

<script setup>
import { reactive, ref } from 'vue'
import api from '../api/client'

const filters = reactive({
  category: '',
  spreadsheet_id: '',
  shortlisted_only: false,
})
const exporting = ref(false)
const error = ref('')
const result = ref(null)

async function runExport() {
  exporting.value = true
  error.value = ''
  result.value = null
  try {
    const payload = {
      category: filters.category || null,
      spreadsheet_id: filters.spreadsheet_id || null,
      shortlisted_only: filters.shortlisted_only,
    }
    const { data } = await api.post('/export/google-sheets', payload)
    result.value = data
  } catch (err) {
    error.value = err.response?.data?.detail || 'Google Sheets export failed.'
  } finally {
    exporting.value = false
  }
}
</script>
