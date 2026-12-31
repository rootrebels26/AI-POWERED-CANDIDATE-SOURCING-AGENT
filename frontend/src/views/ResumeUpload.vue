<template>
  <div>
    <h5 class="fw-bold mb-1">Resume Upload & Private Extraction</h5>
    <p class="small text-muted mb-3">Upload PDF, DOCX, or TXT resumes. Files are stored privately and never exposed via public URLs.</p>

    <div class="card p-4 mb-3">
      <div class="row g-2 align-items-end">
        <div class="col-md-5">
          <label class="form-label small">Select Resume (PDF, DOCX, TXT)</label>
          <input type="file" accept=".pdf,.docx,.txt" class="form-control form-control-sm" @change="onFile" />
        </div>
        <div class="col-md-4">
          <label class="form-label small">Attach to Candidate ID (optional)</label>
          <input v-model="candidateId" type="number" class="form-control form-control-sm" placeholder="Leave blank to create new" />
        </div>
        <div class="col-md-3">
          <button class="btn btn-sm btn-primary w-100" :disabled="!file || uploading" @click="upload">
            {{ uploading ? 'Extracting...' : 'Upload & Extract' }}
          </button>
        </div>
      </div>
    </div>

    <div v-if="result" class="card p-3">
      <h6 class="fw-semibold text-success mb-2">Resume Extracted (Candidate #{{ result.candidate_id }})</h6>
      <div class="row g-2 small mb-2">
        <div class="col-md-4"><strong>Name:</strong> {{ result.extracted_data.name || 'Not detected' }}</div>
        <div class="col-md-4"><strong>Email:</strong> {{ result.extracted_data.email || 'Not detected' }}</div>
        <div class="col-md-4"><strong>Experience:</strong> {{ result.extracted_data.experience_years }} yrs</div>
      </div>
      <div class="mb-2">
        <strong class="small d-block mb-1">Extracted Skills:</strong>
        <SkillBadge v-for="sk in result.extracted_data.skills" :key="sk" :skill="sk" />
      </div>
      <router-link :to="`/candidates/${result.candidate_id}`" class="btn btn-sm btn-outline-primary align-self-start">
        Review & Edit Candidate Profile →
      </router-link>
    </div>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import api from '../api/client'
import SkillBadge from '../components/SkillBadge.vue'

const file = ref(null)
const candidateId = ref('')
const uploading = ref(false)
const result = ref(null)

function onFile(e) {
  file.value = e.target.files[0] || null
}

async function upload() {
  if (!file.value) return
  uploading.value = true
  try {
    const fd = new FormData()
    fd.append('file', file.value)
    if (candidateId.value) fd.append('candidate_id', candidateId.value)
    const { data } = await api.post('/resumes/upload', fd)
    result.value = data
  } finally {
    uploading.value = false
  }
}
</script>
