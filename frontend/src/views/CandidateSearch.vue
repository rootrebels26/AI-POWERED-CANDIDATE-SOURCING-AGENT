<template>
  <div>
    <div class="d-flex justify-content-between align-items-center mb-3">
      <div>
        <h5 class="fw-bold mb-0">Candidate Search</h5>
        <p class="small text-muted mb-0">Filter by skills (include all, any, exclude), experience, city, and verification status.</p>
      </div>
      <div class="d-flex gap-2">
        <input v-model="savedName" type="text" class="form-control form-control-sm" placeholder="Save search name..." style="width: 180px" />
        <button class="btn btn-sm btn-outline-primary" @click="saveCurrentSearch" :disabled="!savedName.trim()">
          <i class="bi bi-bookmark-plus me-1"></i>Save Search
        </button>
      </div>
    </div>

    <SearchFilters @apply="applySearch" @reset="resetSearch" />

    <div v-if="savedSearches.length" class="mb-3 d-flex flex-wrap gap-2 align-items-center">
      <span class="small text-muted">Saved:</span>
      <button
        v-for="s in savedSearches"
        :key="s.id"
        class="btn btn-sm btn-light border"
        @click="applySearch(s.filters)"
      >
        {{ s.name }}
      </button>
    </div>

    <LoadingState v-if="store.loading" />
    <ErrorState v-else-if="store.error" :message="store.error" />
    <EmptyState v-else-if="!store.items.length" title="No matching candidates" message="Broaden your filters or import candidates." />

    <template v-else>
      <div class="row g-3">
        <div v-for="cand in store.items" :key="cand.id" class="col-md-6 col-lg-4">
          <CandidateCard :candidate="cand" @shortlist="shortlistCandidate" />
        </div>
      </div>
      <Pagination :page="store.page" :total-pages="store.totalPages" :total="store.total" @change="changePage" />
    </template>
  </div>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import api from '../api/client'
import { useCandidateStore } from '../stores/candidates'
import SearchFilters from '../components/SearchFilters.vue'
import CandidateCard from '../components/CandidateCard.vue'
import Pagination from '../components/Pagination.vue'
import LoadingState from '../components/LoadingState.vue'
import EmptyState from '../components/EmptyState.vue'
import ErrorState from '../components/ErrorState.vue'

const store = useCandidateStore()
const currentFilters = ref({})
const savedSearches = ref([])
const savedName = ref('')

async function applySearch(filters, page = 1) {
  currentFilters.value = filters
  await store.fetchCandidates({ ...filters, page, record_history: true })
}

function resetSearch() {
  applySearch({}, 1)
}

function changePage(p) {
  applySearch(currentFilters.value, p)
}

async function shortlistCandidate(id) {
  await api.post(`/shortlist/${id}`, { status: 'Shortlisted' })
  alert('Candidate added to shortlist.')
}

async function loadSaved() {
  const { data } = await api.get('/saved-searches')
  savedSearches.value = data
}

async function saveCurrentSearch() {
  if (!savedName.value.trim()) return
  await api.post('/saved-searches', { name: savedName.value.trim(), filters: currentFilters.value })
  savedName.value = ''
  await loadSaved()
}

onMounted(() => {
  store.fetchCandidates({ page: 1 })
  loadSaved()
})
</script>
