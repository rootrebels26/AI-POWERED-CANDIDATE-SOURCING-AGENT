<template>
  <div>
    <div class="d-flex justify-content-between align-items-center mb-3">
      <div>
        <h5 class="fw-bold mb-0">Candidate Database</h5>
        <p class="small text-muted mb-0">Manage Data Analysts, Data Engineers, deduplication, and manual entries.</p>
      </div>
      <div class="d-flex gap-2">
        <button class="btn btn-sm btn-outline-secondary" @click="runDeduplicate">
          <i class="bi bi-intersect me-1"></i>Scan Duplicates
        </button>
        <button class="btn btn-sm btn-primary" @click="showAddModal = true">
          <i class="bi bi-plus-lg me-1"></i>Add Candidate
        </button>
      </div>
    </div>

    <div v-if="dedupReport" class="alert alert-info small d-flex justify-content-between align-items-center">
      <span>
        Duplicate scan: <strong>{{ dedupReport.total_exact }}</strong> exact matches,
        <strong>{{ dedupReport.total_fuzzy }}</strong> fuzzy suggestions.
      </span>
      <div class="d-flex gap-2">
        <button v-if="dedupReport.total_exact > 0" class="btn btn-sm btn-primary" @click="autoMergeExact">
          Auto-Merge Exact
        </button>
        <button class="btn btn-sm btn-light border" @click="dedupReport = null">Dismiss</button>
      </div>
    </div>

    <div class="card p-3">
      <LoadingState v-if="store.loading" />
      <ErrorState v-else-if="store.error" :message="store.error" />
      <EmptyState v-else-if="!store.items.length" />
      <template v-else>
        <DataTable :columns="columns" :rows="store.items">
          <template #cell-full_name="{ row }">
            <router-link :to="`/candidates/${row.id}`" class="fw-semibold text-decoration-none">
              {{ row.full_name }}
            </router-link>
            <div class="small text-muted">{{ row.email || 'No email' }}</div>
          </template>
          <template #cell-skills="{ row }">
            <SkillBadge v-for="sk in (row.skills || []).slice(0, 4)" :key="sk" :skill="sk" />
          </template>
          <template #cell-match_score="{ value }">
            <MatchScore :score="value" />
          </template>
          <template #cell-verification_status="{ value }">
            <StatusBadge :status="value" />
          </template>
          <template #actions="{ row }">
            <router-link :to="`/candidates/${row.id}`" class="btn btn-sm btn-light border me-1">Details</router-link>
            <button class="btn btn-sm btn-outline-danger" @click="confirmDelete(row)">Delete</button>
          </template>
        </DataTable>
        <Pagination :page="store.page" :total-pages="store.totalPages" :total="store.total" @change="(p) => store.fetchCandidates({ page: p })" />
      </template>
    </div>

    <!-- Add Candidate Modal -->
    <div v-if="showAddModal" class="modal d-block" style="background: rgba(15, 23, 42, 0.45)">
      <div class="modal-dialog modal-lg">
        <div class="modal-content">
          <div class="modal-header">
            <h6 class="modal-title fw-bold">Add Candidate Manually</h6>
            <button type="button" class="btn-close" @click="showAddModal = false"></button>
          </div>
          <form @submit.prevent="createCandidate">
            <div class="modal-body row g-2">
              <div class="col-md-6">
                <label class="form-label small">Full Name *</label>
                <input v-model="form.full_name" class="form-control form-control-sm" required />
              </div>
              <div class="col-md-6">
                <label class="form-label small">Email</label>
                <input v-model="form.email" type="email" class="form-control form-control-sm" />
              </div>
              <div class="col-md-6">
                <label class="form-label small">Current Job Title</label>
                <input v-model="form.current_job_title" class="form-control form-control-sm" placeholder="Azure Data Engineer" />
              </div>
              <div class="col-md-6">
                <label class="form-label small">Current Company</label>
                <input v-model="form.current_company" class="form-control form-control-sm" />
              </div>
              <div class="col-md-4">
                <label class="form-label small">Experience (years)</label>
                <input v-model.number="form.experience_years" type="number" step="0.5" min="0" class="form-control form-control-sm" />
              </div>
              <div class="col-md-4">
                <label class="form-label small">Current Location</label>
                <input v-model="form.current_location" class="form-control form-control-sm" placeholder="Bengaluru" />
              </div>
              <div class="col-md-4">
                <label class="form-label small">Preferred Location</label>
                <input v-model="form.preferred_location" class="form-control form-control-sm" placeholder="Remote / Pune" />
              </div>
              <div class="col-12">
                <label class="form-label small">Technical Skills (comma-separated)</label>
                <input v-model="skillsInput" class="form-control form-control-sm" placeholder="Python, SQL, PySpark, Azure Data Factory" />
              </div>
              <div class="col-md-6">
                <label class="form-label small">LinkedIn / Profile URL</label>
                <input v-model="form.linkedin_url" class="form-control form-control-sm" />
              </div>
              <div class="col-md-6">
                <label class="form-label small">Source Reference</label>
                <input v-model="form.source_reference" class="form-control form-control-sm" placeholder="Referral / Job Board" />
              </div>
            </div>
            <div class="modal-footer">
              <button type="button" class="btn btn-sm btn-light border" @click="showAddModal = false">Cancel</button>
              <button type="submit" class="btn btn-sm btn-primary">Save Candidate</button>
            </div>
          </form>
        </div>
      </div>
    </div>

    <ConfirmationModal
      :show="Boolean(deleteTarget)"
      title="Delete Candidate"
      :message="`Delete ${deleteTarget?.full_name}? This removes their profile and private resume.`"
      confirm-text="Delete"
      @cancel="deleteTarget = null"
      @confirm="doDelete"
    />
  </div>
</template>

<script setup>
import { onMounted, reactive, ref } from 'vue'
import api from '../api/client'
import { useCandidateStore } from '../stores/candidates'
import DataTable from '../components/DataTable.vue'
import SkillBadge from '../components/SkillBadge.vue'
import MatchScore from '../components/MatchScore.vue'
import StatusBadge from '../components/StatusBadge.vue'
import Pagination from '../components/Pagination.vue'
import LoadingState from '../components/LoadingState.vue'
import EmptyState from '../components/EmptyState.vue'
import ErrorState from '../components/ErrorState.vue'
import ConfirmationModal from '../components/ConfirmationModal.vue'

const store = useCandidateStore()
const showAddModal = ref(false)
const deleteTarget = ref(null)
const dedupReport = ref(null)
const skillsInput = ref('')

const form = reactive({
  full_name: '',
  email: '',
  current_job_title: '',
  current_company: '',
  experience_years: 2,
  current_location: '',
  preferred_location: '',
  linkedin_url: '',
  source_name: 'Manual Entry',
  source_reference: '',
})

const columns = [
  { key: 'full_name', label: 'Candidate' },
  { key: 'current_job_title', label: 'Job Title' },
  { key: 'primary_category', label: 'Category' },
  { key: 'experience_years', label: 'Exp (Yrs)' },
  { key: 'current_location', label: 'Location' },
  { key: 'skills', label: 'Skills' },
  { key: 'match_score', label: 'Score' },
  { key: 'verification_status', label: 'Verification' },
]

async function createCandidate() {
  const payload = {
    ...form,
    skills: skillsInput.value.split(',').map((s) => s.trim()).filter(Boolean),
  }
  await api.post('/candidates', payload)
  showAddModal.value = false
  skillsInput.value = ''
  await store.fetchCandidates({ page: 1 })
}

function confirmDelete(row) {
  deleteTarget.value = row
}

async function doDelete() {
  await api.delete(`/candidates/${deleteTarget.value.id}`)
  deleteTarget.value = null
  await store.fetchCandidates({ page: store.page })
}

async function runDeduplicate() {
  const { data } = await api.post('/candidates/deduplicate', { auto_merge_exact: false })
  dedupReport.value = data
}

async function autoMergeExact() {
  const { data } = await api.post('/candidates/deduplicate', { auto_merge_exact: true })
  dedupReport.value = data
  await store.fetchCandidates({ page: 1 })
}

onMounted(() => store.fetchCandidates({ page: 1 }))
</script>
