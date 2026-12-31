<template>
  <div>
    <h5 class="fw-bold mb-1">Import & Candidate Discovery</h5>
    <p class="small text-muted mb-3">Import CSV/XLSX datasets, search permitted public APIs, or use optional Apollo.io.</p>

    <div class="row g-3">
      <!-- CSV / XLSX Import -->
      <div class="col-md-6">
        <div class="card p-3 h-100">
          <h6 class="fw-semibold mb-2">1. Recruiter CSV / Excel Import</h6>
          <p class="small text-muted">Columns supported: <code>full_name, email, phone, job_title, company, experience_years, current_location, preferred_location, skills, linkedin_url</code></p>
          <input type="file" accept=".csv,.xlsx,.xls" class="form-control form-control-sm mb-2" @change="onFileChange" />
          <button class="btn btn-sm btn-primary" :disabled="!selectedFile || importing" @click="uploadTabular">
            {{ importing ? 'Importing...' : 'Upload & Validate' }}
          </button>

          <div v-if="importSummary" class="mt-3 p-2 bg-light rounded border small">
            <div><strong>Total Rows:</strong> {{ importSummary.total_rows }}</div>
            <div class="text-success"><strong>Successful:</strong> {{ importSummary.successful }}</div>
            <div class="text-warning-emphasis"><strong>Duplicates Skipped:</strong> {{ importSummary.duplicates }}</div>
            <div class="text-danger"><strong>Invalid:</strong> {{ importSummary.invalid }}</div>
          </div>
        </div>
      </div>

      <!-- Public Source Discovery -->
      <div class="col-md-6">
        <div class="card p-3 h-100">
          <h6 class="fw-semibold mb-2">2. Authorised Public Source Discovery</h6>
          <div class="row g-2 mb-2">
            <div class="col-md-6">
              <input v-model="pub.target_role" class="form-control form-control-sm" placeholder="Target Role (e.g. Data Engineer)" />
            </div>
            <div class="col-md-6">
              <input v-model="pub.location" class="form-control form-control-sm" placeholder="Location (e.g. India)" />
            </div>
            <div class="col-12">
              <input v-model="pubSkills" class="form-control form-control-sm" placeholder="Skills: Python, SQL, PySpark" />
            </div>
          </div>
          <div class="d-flex gap-2">
            <button class="btn btn-sm btn-outline-primary" @click="searchPublic" :disabled="searching">
              {{ searching ? 'Searching...' : 'Search Public API' }}
            </button>
            <button class="btn btn-sm btn-outline-secondary" @click="searchApollo" :disabled="searching">
              Search Apollo (Optional)
            </button>
          </div>
          <div v-if="discoveryNote" class="small text-muted mt-2">{{ discoveryNote }}</div>
        </div>
      </div>
    </div>

    <div v-if="discovered.length" class="card p-3 mt-3">
      <div class="d-flex justify-content-between align-items-center mb-2">
        <h6 class="fw-semibold mb-0">Discovered Profiles ({{ discovered.length }})</h6>
        <button class="btn btn-sm btn-success" @click="importDiscovered">Import All to Database</button>
      </div>
      <div class="table-responsive">
        <table class="table table-sm align-middle mb-0">
          <thead>
            <tr>
              <th>Name</th>
              <th>Role</th>
              <th>Location</th>
              <th>Source</th>
              <th>Profile URL</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="(d, idx) in discovered" :key="idx">
              <td>{{ d.full_name }}</td>
              <td>{{ d.current_job_title }}</td>
              <td>{{ d.current_location }}</td>
              <td>{{ d.source_name }}</td>
              <td><a :href="d.source_url" target="_blank" class="small">View</a></td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  </div>
</template>

<script setup>
import { reactive, ref } from 'vue'
import api from '../api/client'

const selectedFile = ref(null)
const importing = ref(false)
const importSummary = ref(null)

const pub = reactive({ query: '', target_role: 'Data Engineer', location: 'India' })
const pubSkills = ref('Python, SQL, PySpark')
const searching = ref(false)
const discovered = ref([])
const discoveryNote = ref('')

function onFileChange(e) {
  selectedFile.value = e.target.files[0] || null
}

async function uploadTabular() {
  if (!selectedFile.value) return
  importing.value = true
  try {
    const fd = new FormData()
    fd.append('file', selectedFile.value)
    const { data } = await api.post('/candidates/import', fd)
    importSummary.value = data
  } finally {
    importing.value = false
  }
}

async function searchPublic() {
  searching.value = true
  discoveryNote.value = ''
  try {
    const { data } = await api.post('/discovery/search', {
      ...pub,
      skills: pubSkills.value.split(',').map((s) => s.trim()).filter(Boolean),
    })
    discovered.value = data.results || []
    discoveryNote.value = data.note || ''
  } finally {
    searching.value = false
  }
}

async function searchApollo() {
  searching.value = true
  discoveryNote.value = ''
  try {
    const { data } = await api.post('/discovery/apollo', {
      job_titles: pub.target_role ? [pub.target_role] : ['Data Engineer'],
      locations: pub.location ? [pub.location] : ['India'],
      skills: pubSkills.value.split(',').map((s) => s.trim()).filter(Boolean),
    })
    discovered.value = data.results || []
    discoveryNote.value = data.message || ''
  } finally {
    searching.value = false
  }
}

async function importDiscovered() {
  const { data } = await api.post('/discovery/import', {
    candidates: discovered.value,
    source_name: discovered.value[0]?.source_name || 'Public Source',
  })
  alert(`Imported ${data.imported} candidates (${data.duplicates} duplicates skipped).`)
  discovered.value = []
}
</script>
