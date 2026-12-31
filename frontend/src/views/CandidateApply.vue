<template>
  <div class="min-vh-100 bg-light py-5 px-3">
    <div class="container" style="max-width: 720px">
      <div class="card p-4">
        <div class="mb-3">
          <span class="badge bg-primary mb-2">NITYA CLOUDTECH CAREERS</span>
          <h4 class="fw-bold mb-1">Candidate Application Form</h4>
          <p class="small text-muted mb-0">Apply for Data Analyst & Data Engineer opportunities across India.</p>
        </div>

        <div v-if="submitted" class="alert alert-success">
          Thank you! Your application has been securely recorded. Our recruitment team will review your profile.
        </div>

        <form v-else @submit.prevent="submitApp" class="row g-3">
          <div class="col-md-6">
            <label class="form-label small">Full Name *</label>
            <input v-model="form.full_name" class="form-control form-control-sm" required />
          </div>
          <div class="col-md-6">
            <label class="form-label small">Email *</label>
            <input v-model="form.email" type="email" class="form-control form-control-sm" required />
          </div>
          <div class="col-md-6">
            <label class="form-label small">Phone (optional)</label>
            <input v-model="form.phone" class="form-control form-control-sm" />
          </div>
          <div class="col-md-6">
            <label class="form-label small">Current Job Title *</label>
            <input v-model="form.current_job_title" class="form-control form-control-sm" required placeholder="Data Analyst" />
          </div>
          <div class="col-md-4">
            <label class="form-label small">Experience (Years) *</label>
            <input v-model.number="form.experience_years" type="number" step="0.5" min="0" class="form-control form-control-sm" required />
          </div>
          <div class="col-md-4">
            <label class="form-label small">Current City *</label>
            <input v-model="form.current_city" class="form-control form-control-sm" required placeholder="Bengaluru" />
          </div>
          <div class="col-md-4">
            <label class="form-label small">Preferred City</label>
            <input v-model="form.preferred_city" class="form-control form-control-sm" placeholder="Pune / Remote" />
          </div>
          <div class="col-md-6">
            <label class="form-label small">Preferred Job Category *</label>
            <select v-model="form.preferred_job_category" class="form-select form-select-sm">
              <option value="Data Analyst">Data Analyst</option>
              <option value="Data Engineer">Data Engineer</option>
            </select>
          </div>
          <div class="col-md-6">
            <label class="form-label small">LinkedIn URL</label>
            <input v-model="form.linkedin_url" class="form-control form-control-sm" placeholder="https://linkedin.com/in/..." />
          </div>
          <div class="col-12">
            <label class="form-label small">Technical Skills (comma-separated) *</label>
            <input v-model="skillsText" class="form-control form-control-sm" required placeholder="SQL, Python, Power BI, PySpark" />
          </div>
          <div class="col-12">
            <div class="form-check">
              <input id="cProc" v-model="form.consent_processing" class="form-check-input" type="checkbox" required />
              <label class="form-check-label small" for="cProc">
                I consent to Nitya CloudTech storing and processing my profile for recruitment purposes.
              </label>
            </div>
            <div class="form-check">
              <input id="cEmail" v-model="form.consent_email" class="form-check-input" type="checkbox" />
              <label class="form-check-label small" for="cEmail">
                I agree to receive recruitment emails regarding relevant roles.
              </label>
            </div>
          </div>
          <div class="col-12">
            <button class="btn btn-primary btn-sm" :disabled="loading">
              {{ loading ? 'Submitting...' : 'Submit Application' }}
            </button>
          </div>
        </form>
      </div>
    </div>
  </div>
</template>

<script setup>
import { reactive, ref } from 'vue'
import api from '../api/client'

const form = reactive({
  full_name: '',
  email: '',
  phone: '',
  current_job_title: '',
  experience_years: 1,
  current_city: '',
  preferred_city: '',
  preferred_job_category: 'Data Analyst',
  linkedin_url: '',
  consent_processing: true,
  consent_email: true,
})
const skillsText = ref('')
const loading = ref(false)
const submitted = ref(false)

async function submitApp() {
  loading.value = true
  try {
    await api.post('/apply', {
      ...form,
      skills: skillsText.value.split(',').map((s) => s.trim()).filter(Boolean),
    })
    submitted.value = true
  } catch (err) {
    alert(err.response?.data?.detail || 'Submission failed')
  } finally {
    loading.value = false
  }
}
</script>
