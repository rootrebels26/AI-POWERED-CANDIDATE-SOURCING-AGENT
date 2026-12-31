<template>
  <div>
    <div class="d-flex justify-content-between align-items-center mb-3">
      <div>
        <h5 class="fw-bold mb-0">Job Requirements</h5>
        <p class="small text-muted mb-0">Define open roles and automatically score candidates against them.</p>
      </div>
      <button class="btn btn-sm btn-primary" @click="showCreate = true">
        <i class="bi bi-plus-lg me-1"></i>New Job Requirement
      </button>
    </div>

    <LoadingState v-if="loading" />
    <EmptyState v-else-if="!jobs.length" title="No job requirements yet" />

    <div v-else class="row g-3">
      <div v-for="job in jobs" :key="job.id" class="col-md-6">
        <div class="card p-3 h-100">
          <div class="d-flex justify-content-between align-items-start mb-2">
            <div>
              <router-link :to="`/jobs/${job.id}`" class="fw-bold text-decoration-none text-dark fs-6">
                {{ job.job_title }}
              </router-link>
              <div class="small text-muted">{{ job.company }} · {{ job.required_category }} · {{ job.min_experience }}-{{ job.max_experience }} yrs</div>
            </div>
            <StatusBadge :status="job.hiring_status" />
          </div>
          <div class="mb-2">
            <SkillBadge v-for="sk in job.required_skills" :key="sk" :skill="sk" />
          </div>
          <div class="mt-auto d-flex justify-content-between align-items-center pt-2 border-top">
            <span class="small text-muted">{{ (job.preferred_cities || []).join(', ') || 'India' }}</span>
            <div class="d-flex gap-2">
              <button class="btn btn-sm btn-outline-primary" @click="runMatch(job.id)">Run AI Match</button>
              <router-link :to="`/jobs/${job.id}`" class="btn btn-sm btn-light border">View Matches</router-link>
            </div>
          </div>
        </div>
      </div>
    </div>

    <!-- Create Job Modal -->
    <div v-if="showCreate" class="modal d-block" style="background: rgba(15, 23, 42, 0.45)">
      <div class="modal-dialog modal-lg">
        <div class="modal-content">
          <div class="modal-header">
            <h6 class="modal-title fw-bold">Create Job Requirement</h6>
            <button type="button" class="btn-close" @click="showCreate = false"></button>
          </div>
          <form @submit.prevent="createJob">
            <div class="modal-body row g-2">
              <div class="col-md-6">
                <label class="form-label small">Job Title *</label>
                <input v-model="form.job_title" class="form-control form-control-sm" required />
              </div>
              <div class="col-md-6">
                <label class="form-label small">Category *</label>
                <select v-model="form.required_category" class="form-select form-select-sm">
                  <option value="Data Analyst">Data Analyst</option>
                  <option value="Data Engineer">Data Engineer</option>
                </select>
              </div>
              <div class="col-md-6">
                <label class="form-label small">Required Skills (comma-sep)</label>
                <input v-model="reqSkills" class="form-control form-control-sm" placeholder="Python, SQL, PySpark" />
              </div>
              <div class="col-md-6">
                <label class="form-label small">Preferred Cities (comma-sep)</label>
                <input v-model="cities" class="form-control form-control-sm" placeholder="Bengaluru, Pune, Hyderabad" />
              </div>
              <div class="col-md-6">
                <label class="form-label small">Min Experience</label>
                <input v-model.number="form.min_experience" type="number" step="0.5" class="form-control form-control-sm" />
              </div>
              <div class="col-md-6">
                <label class="form-label small">Max Experience</label>
                <input v-model.number="form.max_experience" type="number" step="0.5" class="form-control form-control-sm" />
              </div>
              <div class="col-12">
                <label class="form-label small">Job Description</label>
                <textarea v-model="form.job_description" rows="3" class="form-control form-control-sm"></textarea>
              </div>
            </div>
            <div class="modal-footer">
              <button type="button" class="btn btn-sm btn-light border" @click="showCreate = false">Cancel</button>
              <button type="submit" class="btn btn-sm btn-primary">Create & Match</button>
            </div>
          </form>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { onMounted, reactive, ref } from 'vue'
import api from '../api/client'
import SkillBadge from '../components/SkillBadge.vue'
import StatusBadge from '../components/StatusBadge.vue'
import LoadingState from '../components/LoadingState.vue'
import EmptyState from '../components/EmptyState.vue'

const jobs = ref([])
const loading = ref(true)
const showCreate = ref(false)
const reqSkills = ref('')
const cities = ref('Bengaluru, Pune, Hyderabad')

const form = reactive({
  job_title: '',
  company: 'Nitya CloudTech',
  required_category: 'Data Engineer',
  min_experience: 1,
  max_experience: 5,
  job_description: '',
})

async function loadJobs() {
  loading.value = true
  try {
    const { data } = await api.get('/jobs')
    jobs.value = data
  } finally {
    loading.value = false
  }
}

async function createJob() {
  await api.post('/jobs', {
    ...form,
    required_skills: reqSkills.value.split(',').map((s) => s.trim()).filter(Boolean),
    preferred_cities: cities.value.split(',').map((s) => s.trim()).filter(Boolean),
  })
  showCreate.value = false
  await loadJobs()
}

async function runMatch(id) {
  const { data } = await api.post(`/jobs/${id}/match`)
  alert(`Scored ${data.total_matched} candidates against this job requirement.`)
}

onMounted(loadJobs)
</script>
