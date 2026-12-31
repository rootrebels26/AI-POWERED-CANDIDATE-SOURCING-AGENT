<template>
  <div>
    <h5 class="fw-bold mb-1">Integrations & API Keys</h5>
    <p class="small text-muted mb-3">All integrations are optional. Stored secrets are encrypted and masked after saving.</p>

    <LoadingState v-if="loading" />
    <div v-else class="row g-3">
      <!-- Gemini -->
      <div class="col-md-6">
        <div class="card p-3 h-100">
          <div class="d-flex justify-content-between align-items-center mb-2">
            <h6 class="fw-semibold mb-0">Google Gemini (Free Tier Optional)</h6>
            <StatusBadge :status="getStatus('gemini')" />
          </div>
          <p class="small text-muted mb-2">Enhances profile summaries. Local TF-IDF + rule engine runs automatically when missing.</p>
          <div class="small text-muted mb-2" v-if="getMasked('gemini')">Saved key: <code>{{ getMasked('gemini') }}</code></div>
          <input v-model="geminiKey" type="password" class="form-control form-control-sm mb-2" placeholder="Enter Gemini API Key" />
          <div class="d-flex gap-2">
            <button class="btn btn-sm btn-primary" @click="saveGemini">Save</button>
            <button class="btn btn-sm btn-outline-secondary" @click="testProvider('gemini')">Test Connection</button>
            <button class="btn btn-sm btn-outline-danger ms-auto" @click="disconnect('gemini')">Disconnect</button>
          </div>
        </div>
      </div>

      <!-- Apollo -->
      <div class="col-md-6">
        <div class="card p-3 h-100">
          <div class="d-flex justify-content-between align-items-center mb-2">
            <h6 class="fw-semibold mb-0">Apollo.io (Optional)</h6>
            <StatusBadge :status="getStatus('apollo')" />
          </div>
          <p class="small text-muted mb-2">Optional people search connector. System works normally without Apollo credentials.</p>
          <div class="small text-muted mb-2" v-if="getMasked('apollo')">Saved key: <code>{{ getMasked('apollo') }}</code></div>
          <input v-model="apolloKey" type="password" class="form-control form-control-sm mb-2" placeholder="Enter Apollo API Key" />
          <div class="d-flex gap-2">
            <button class="btn btn-sm btn-primary" @click="saveApollo">Save</button>
            <button class="btn btn-sm btn-outline-secondary" @click="testProvider('apollo')">Test Connection</button>
            <button class="btn btn-sm btn-outline-danger ms-auto" @click="disconnect('apollo')">Disconnect</button>
          </div>
        </div>
      </div>

      <!-- Google OAuth -->
      <div class="col-md-6">
        <div class="card p-3 h-100">
          <div class="d-flex justify-content-between align-items-center mb-2">
            <h6 class="fw-semibold mb-0">Google OAuth 2.0 (Google Sheets Export)</h6>
            <StatusBadge :status="getStatus('google_oauth')" />
          </div>
          <p class="small text-muted mb-2">Configure OAuth Client ID & Secret to export directly to Google Sheets.</p>
          <input v-model="google.client_id" class="form-control form-control-sm mb-2" placeholder="Google Client ID" />
          <input v-model="google.client_secret" type="password" class="form-control form-control-sm mb-2" placeholder="Google Client Secret" />
          <input v-model="google.redirect_uri" class="form-control form-control-sm mb-2" placeholder="Redirect URI" />
          <div class="d-flex gap-2">
            <button class="btn btn-sm btn-primary" @click="saveGoogle">Save Config</button>
            <button class="btn btn-sm btn-outline-primary" @click="connectGoogle">Connect Google</button>
            <button class="btn btn-sm btn-outline-secondary" @click="testProvider('google_oauth')">Test</button>
          </div>
        </div>
      </div>

      <!-- Ollama -->
      <div class="col-md-6">
        <div class="card p-3 h-100">
          <div class="d-flex justify-content-between align-items-center mb-2">
            <h6 class="fw-semibold mb-0">Local Ollama (Free Local LLM)</h6>
            <StatusBadge :status="getStatus('ollama')" />
          </div>
          <p class="small text-muted mb-2">Optional local LLM inference at <code>http://localhost:11434</code>.</p>
          <button class="btn btn-sm btn-outline-secondary" @click="testProvider('ollama')">Test Local Ollama</button>
        </div>
      </div>
    </div>

    <div v-if="testMessage" class="alert alert-info mt-3 small mb-0">{{ testMessage }}</div>
  </div>
</template>

<script setup>
import { onMounted, reactive, ref } from 'vue'
import api from '../api/client'
import StatusBadge from '../components/StatusBadge.vue'
import LoadingState from '../components/LoadingState.vue'

const loading = ref(true)
const integrations = ref([])
const geminiKey = ref('')
const apolloKey = ref('')
const testMessage = ref('')

const google = reactive({
  client_id: '',
  client_secret: '',
  redirect_uri: 'http://localhost:8000/api/integrations/google/callback',
})

function findInt(provider) {
  return integrations.value.find((i) => i.provider === provider)
}
function getStatus(provider) {
  return findInt(provider)?.status || 'Not Connected'
}
function getMasked(provider) {
  return findInt(provider)?.masked_secret || ''
}

async function load() {
  loading.value = true
  try {
    const { data } = await api.get('/integrations')
    integrations.value = data
  } finally {
    loading.value = false
  }
}

async function saveGemini() {
  await api.post('/integrations/gemini/connect', { api_key: geminiKey.value, is_enabled: true })
  geminiKey.value = ''
  await load()
}

async function saveApollo() {
  await api.post('/integrations/apollo/connect', { api_key: apolloKey.value, is_enabled: true })
  apolloKey.value = ''
  await load()
}

async function saveGoogle() {
  await api.post('/integrations/google/config', google)
  google.client_secret = ''
  await load()
}

async function connectGoogle() {
  try {
    const { data } = await api.post('/integrations/google/connect')
    window.location.href = data.auth_url
  } catch (err) {
    testMessage.value = err.response?.data?.detail || 'Configure Client ID & Secret first.'
  }
}

async function testProvider(provider) {
  const { data } = await api.post(`/integrations/${provider}/test`)
  testMessage.value = `${provider}: ${data.status} — ${data.detail}`
  await load()
}

async function disconnect(provider) {
  await api.delete(`/integrations/${provider}`)
  await load()
}

onMounted(load)
</script>
