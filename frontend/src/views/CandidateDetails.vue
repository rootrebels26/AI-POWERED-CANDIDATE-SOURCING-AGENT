<template>
  <div>
    <LoadingState v-if="loading" />
    <ErrorState v-else-if="error" :message="error" />
    <template v-else-if="candidate">
      <div class="d-flex justify-content-between align-items-start mb-3">
        <div>
          <h4 class="fw-bold mb-1">{{ candidate.full_name }}</h4>
          <p class="text-muted mb-0">
            {{ candidate.current_job_title || 'Technical Candidate' }}
            <span v-if="candidate.current_company"> at {{ candidate.current_company }}</span>
            · {{ candidate.experience_years }} yrs · {{ candidate.current_location || 'India' }}
          </p>
        </div>
        <div class="d-flex gap-2">
          <button class="btn btn-sm btn-outline-primary" @click="runAIAnalysis" :disabled="analyzing">
            <i class="bi bi-cpu me-1"></i>{{ analyzing ? 'Analyzing...' : 'Run AI Analysis' }}
          </button>
          <button class="btn btn-sm btn-primary" @click="addToShortlist">
            <i class="bi bi-star me-1"></i>Shortlist
          </button>
        </div>
      </div>

      <div class="row g-3">
        <div class="col-md-8">
          <div class="card p-3 mb-3">
            <h6 class="fw-semibold mb-2">Profile Summary & Skills</h6>
            <p class="small text-secondary">{{ candidate.professional_summary || 'No summary yet. Click "Run AI Analysis" to generate one from profile & resume.' }}</p>
            <div>
              <SkillBadge v-for="sk in candidate.skills" :key="sk" :skill="sk" />
            </div>
          </div>

          <div v-if="aiResult" class="card p-3 mb-3 border-primary-subtle">
            <h6 class="fw-semibold text-primary mb-2">AI Profile Analysis ({{ aiResult.ai_provider }})</h6>
            <div class="row g-2 small">
              <div class="col-md-4"><strong>Category:</strong> {{ aiResult.primary_category }}</div>
              <div class="col-md-4"><strong>Seniority:</strong> {{ aiResult.seniority }}</div>
              <div class="col-md-4"><strong>Confidence:</strong> {{ (aiResult.confidence_level * 100).toFixed(0) }}%</div>
              <div class="col-12"><strong>Explanation:</strong> {{ aiResult.matching_explanation }}</div>
            </div>
          </div>

          <div class="card p-3">
            <h6 class="fw-semibold mb-2">Outreach Draft (Requires Admin Approval)</h6>
            <form @submit.prevent="submitOutreachDraft">
              <div class="mb-2">
                <input v-model="outreach.subject" class="form-control form-control-sm" placeholder="Subject" required />
              </div>
              <div class="mb-2">
                <textarea v-model="outreach.draft_message" rows="3" class="form-control form-control-sm" placeholder="Write outreach draft..." required></textarea>
              </div>
              <button class="btn btn-sm btn-outline-primary">Submit for Admin Approval</button>
              <span v-if="outreachMsg" class="small ms-2 text-success">{{ outreachMsg }}</span>
            </form>
          </div>
        </div>

        <div class="col-md-4">
          <div class="card p-3 mb-3">
            <h6 class="fw-semibold mb-2">Contact & Verification</h6>
            <div class="small mb-1"><strong>Email:</strong> {{ candidate.email || 'Not available' }}</div>
            <div class="small mb-1"><strong>Phone:</strong> {{ candidate.phone || 'Not available' }}</div>
            <div class="small mb-2">
              <strong>Verification:</strong> <StatusBadge :status="candidate.verification_status" />
            </div>
            <button v-if="candidate.email" class="btn btn-sm btn-light border w-100" @click="verifyEmail">
              Check Email Syntax
            </button>
          </div>

          <div class="card p-3">
            <h6 class="fw-semibold mb-2">Source Provenance</h6>
            <div class="small mb-1"><strong>Source:</strong> {{ candidate.source_name }}</div>
            <div class="small mb-1"><strong>Reference:</strong> {{ candidate.source_reference || 'N/A' }}</div>
            <div class="small mb-1"><strong>Consent:</strong> {{ candidate.consent_status }}</div>
            <div class="small"><strong>Outreach Status:</strong> <StatusBadge :status="candidate.outreach_status" /></div>
          </div>
        </div>
      </div>
    </template>
  </div>
</template>

<script setup>
import { onMounted, reactive, ref } from 'vue'
import { useRoute } from 'vue-router'
import api from '../api/client'
import SkillBadge from '../components/SkillBadge.vue'
import StatusBadge from '../components/StatusBadge.vue'
import LoadingState from '../components/LoadingState.vue'
import ErrorState from '../components/ErrorState.vue'

const route = useRoute()
const candidate = ref(null)
const loading = ref(true)
const error = ref('')
const analyzing = ref(false)
const aiResult = ref(null)
const outreachMsg = ref('')

const outreach = reactive({
  subject: 'Opportunity at Nitya CloudTech',
  draft_message: '',
})

async function loadCandidate() {
  loading.value = true
  try {
    const { data } = await api.get(`/candidates/${route.params.id}`)
    candidate.value = data
  } catch (err) {
    error.value = err.response?.data?.detail || 'Candidate not found'
  } finally {
    loading.value = false
  }
}

async function runAIAnalysis() {
  analyzing.value = true
  try {
    const { data } = await api.post('/ai/analyse', { candidate_id: candidate.value.id })
    aiResult.value = data
    await loadCandidate()
  } finally {
    analyzing.value = false
  }
}

async function addToShortlist() {
  await api.post(`/shortlist/${candidate.value.id}`, { status: 'Shortlisted' })
  alert('Added to shortlist!')
}

async function verifyEmail() {
  await api.post('/verification/email', { email: candidate.value.email, candidate_id: candidate.value.id })
  await loadCandidate()
}

async function submitOutreachDraft() {
  outreachMsg.value = ''
  try {
    await api.post('/outreach/draft', {
      candidate_id: candidate.value.id,
      channel: 'email',
      subject: outreach.subject,
      draft_message: outreach.draft_message,
    })
    outreachMsg.value = 'Draft submitted for admin approval.'
    outreach.draft_message = ''
    await loadCandidate()
  } catch (err) {
    alert(err.response?.data?.detail || 'Could not create draft')
  }
}

onMounted(loadCandidate)
</script>
