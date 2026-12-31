<template>
  <div>
    <h5 class="fw-bold mb-1">Outreach Approval Queue</h5>
    <p class="small text-muted mb-3">Human-controlled workflow: no candidate is ever contacted without explicit administrator approval.</p>

    <LoadingState v-if="loading" />
    <EmptyState v-else-if="!approvals.length" title="No pending outreach drafts" />

    <div v-else class="card p-3 mb-4">
      <div class="table-responsive">
        <table class="table table-hover align-middle mb-0">
          <thead>
            <tr>
              <th>Candidate</th>
              <th>Channel</th>
              <th>Subject & Draft</th>
              <th>Status</th>
              <th class="text-end">Admin Decision</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="a in approvals" :key="a.id">
              <td>
                <router-link :to="`/candidates/${a.candidate_id}`" class="fw-semibold text-decoration-none">
                  {{ a.candidate_name }}
                </router-link>
                <div class="small text-muted">{{ a.candidate_email || 'No email' }}</div>
              </td>
              <td class="text-uppercase small">{{ a.channel }}</td>
              <td>
                <div class="fw-medium small">{{ a.subject }}</div>
                <div class="small text-muted">{{ a.draft_message }}</div>
              </td>
              <td><StatusBadge :status="a.status" /></td>
              <td class="text-end">
                <div v-if="a.status === 'Pending Approval'" class="d-flex gap-1 justify-content-end">
                  <button class="btn btn-sm btn-success" @click="approve(a.id)">Approve</button>
                  <button class="btn btn-sm btn-outline-danger" @click="reject(a.id)">Reject</button>
                </div>
                <span v-else class="small text-muted">Reviewed</span>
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
import StatusBadge from '../components/StatusBadge.vue'
import LoadingState from '../components/LoadingState.vue'
import EmptyState from '../components/EmptyState.vue'

const loading = ref(true)
const approvals = ref([])

async function load() {
  loading.value = true
  try {
    const { data } = await api.get('/outreach')
    approvals.value = data.approvals || []
  } finally {
    loading.value = false
  }
}

async function approve(id) {
  await api.post(`/outreach/${id}/approve`, { review_notes: 'Approved by Admin' })
  await load()
}

async function reject(id) {
  await api.post(`/outreach/${id}/reject`, { review_notes: 'Rejected by Admin' })
  await load()
}

onMounted(load)
</script>
