<template>
  <div class="min-vh-100 d-flex align-items-center justify-content-center bg-light p-3">
    <div class="card p-4" style="max-width: 420px; width: 100%">
      <div class="text-center mb-4">
        <span class="badge bg-primary fs-6 px-3 py-2 mb-2">NITYA CLOUDTECH</span>
        <h5 class="fw-bold mb-1">Candidate Sourcing AI</h5>
        <p class="small text-muted mb-0">Sign in to the Recruitment Intelligence Platform</p>
      </div>

      <div v-if="error" class="alert alert-danger py-2 small">{{ error }}</div>

      <form @submit.prevent="submit">
        <div class="mb-3" v-if="isRegister">
          <label class="form-label small fw-medium">Full Name</label>
          <input v-model="fullName" type="text" class="form-control" required placeholder="Priya Sharma" />
        </div>
        <div class="mb-3">
          <label class="form-label small fw-medium">Email Address</label>
          <input v-model="email" type="email" class="form-control" required placeholder="admin@nityacloudtech.com" />
        </div>
        <div class="mb-3">
          <label class="form-label small fw-medium">Password</label>
          <input v-model="password" type="password" class="form-control" required minlength="6" />
        </div>
        <button class="btn btn-primary w-100 mb-3" :disabled="loading">
          <span v-if="loading" class="spinner-border spinner-border-sm me-1"></span>
          {{ isRegister ? 'Create Account' : 'Sign In' }}
        </button>
      </form>

      <div class="text-center small">
        <a href="#" @click.prevent="isRegister = !isRegister" class="text-decoration-none">
          {{ isRegister ? 'Already have an account? Sign in' : 'Need a recruiter account? Register' }}
        </a>
        <div class="mt-2">
          <router-link to="/apply" class="text-muted text-decoration-none">
            Are you a candidate? Apply here →
          </router-link>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '../stores/auth'

const router = useRouter()
const auth = useAuthStore()

const isRegister = ref(false)
const fullName = ref('')
const email = ref('')
const password = ref('')
const loading = ref(false)
const error = ref('')

async function submit() {
  loading.value = true
  error.value = ''
  try {
    if (isRegister.value) {
      await auth.register({ email: email.value, full_name: fullName.value, password: password.value })
    } else {
      await auth.login(email.value, password.value)
    }
    router.push('/dashboard')
  } catch (err) {
    error.value = err.response?.data?.detail || 'Authentication failed'
  } finally {
    loading.value = false
  }
}
</script>
