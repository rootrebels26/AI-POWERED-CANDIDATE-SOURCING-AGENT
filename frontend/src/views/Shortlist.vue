<template>
  <div>
    <div class="d-flex justify-content-between align-items-center mb-3">
      <div>
        <h5 class="fw-bold mb-0">Shortlisted Candidates</h5>
        <p class="small text-muted mb-0">Track candidate stages, recruiter notes, and export shortlisted talent.</p>
      </div>
      <select v-model="statusFilter" class="form-select form-select-sm" style="width: 180px" @change="load">
        <option value="">All Statuses</option>
        <option v-for="s in statuses" :key="s" :value="s">{{ s }}</option>
      </select>
    </div>

    <LoadingState v-if="loading" />
    <EmptyState v-else-if="!entries.length" title="Shortlist is empty" />

    <div v-else class="card p-3">
      <div class="table-responsive">
        <table class="table table-hover align-middle mb-0">
          <thead>
            <tr>
              <th>Candidate</th>
              <th>Job Requirement</th>
              <th>Score</th>
              <th>Status</th>
              <th>Notes</th>
              <th class="text-end">Actions</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="e in entries" :key="e.id">
              <td>
                <router-link :to="`/candidates/${e.candidate_id}`" class="fw-semibold text-decoration-none">
                  {{ e.candidate.full_name }}
                </router-link>
                <div class="small text-muted">{{ e.candidate.current_job_title }}</div>
              </td>
              <td class="small">{{ e.job_title }}</td>
              <td><MatchScore :score="e.match_score" /></td>
              <td>
                <select v-model="e.status" class="form-select form-select-sm" @change="updateEntry(e)">
                  <option v-for="s in statuses" :key="s" :value="s">{{ s }}</option>
                </select>
              </td>
              <td>
                <input v-model="e.notes" class="form-control form-control-sm" placeholder="Add note..." @blur="updateEntry(e)" />
              </td>
              <td class="text-end">
                <button class="btn btn-sm btn-outline-danger" @click="removeEntry(e.candidate_id)">Remove</button>
              </td>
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
import MatchScore from '../components/MatchScore.vue'
import LoadingState from '../components/LoadingState.vue'
import EmptyState from '../components/EmptyState.vue'

const statuses = ['New', 'Under Review', 'Shortlisted', 'Rejected', 'On Hold', 'Selected']
const statusFilter = ref('')
const loading = ref(true)
const entries = ref([])

async function load() {
  loading.value = true
  try {
    const { data } = await api.get('/shortlist', { params: statusFilter.value ? { status: statusFilter.value } : {} })
    entries.value = data
  } finally {
    loading.value = false
  }
}

async function updateEntry(e) {
  await api.put(`/shortlist/${e.candidate_id}`, { status: e.status, notes: e.notes })
}

async function removeEntry(candId) {
  await api.delete(`/shortlist/${candId}`)
  await load()
}

onMounted(load)
</script>
