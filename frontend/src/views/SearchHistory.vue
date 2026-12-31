<template>
  <div>
    <h5 class="fw-bold mb-1">Search & Discovery History</h5>
    <p class="small text-muted mb-3">Recent candidate searches and discovery queries.</p>

    <LoadingState v-if="loading" />
    <EmptyState v-else-if="!history.length" title="No search history yet" />

    <div v-else class="card p-3">
      <div class="table-responsive">
        <table class="table table-sm align-middle mb-0">
          <thead>
            <tr>
              <th>Type</th>
              <th>Query</th>
              <th>Results</th>
              <th>Timestamp</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="h in history" :key="h.id">
              <td><span class="badge bg-light text-dark border">{{ h.search_type }}</span></td>
              <td class="small">{{ h.query_text || 'Filter search' }}</td>
              <td class="small fw-semibold">{{ h.result_count }}</td>
              <td class="small text-muted">{{ new Date(h.searched_at).toLocaleString() }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  </div>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import api from '../api/client'
import LoadingState from '../components/LoadingState.vue'
import EmptyState from '../components/EmptyState.vue'

const loading = ref(true)
const history = ref([])

onMounted(async () => {
  try {
    const { data } = await api.get('/search-history')
    history.value = data
  } finally {
    loading.value = false
  }
})
</script>
