<template>
  <header class="navbar bg-white border-bottom px-4 py-2 d-flex justify-content-between align-items-center">
    <div class="d-flex align-items-center gap-3">
      <h6 class="mb-0 fw-semibold text-dark">{{ pageTitle }}</h6>
    </div>
    <div class="d-flex align-items-center gap-3">
      <router-link to="/apply" target="_blank" class="btn btn-sm btn-outline-primary">
        <i class="bi bi-box-arrow-up-right me-1"></i>Public Apply Form
      </router-link>
      <div class="dropdown" v-if="auth.user">
        <span class="small text-muted me-2">
          <i class="bi bi-person-circle me-1"></i>{{ auth.user.full_name }}
          <span class="badge bg-light text-dark border ms-1 text-uppercase">{{ auth.user.role }}</span>
        </span>
        <button class="btn btn-sm btn-outline-secondary" @click="handleLogout">
          <i class="bi bi-box-arrow-right me-1"></i>Logout
        </button>
      </div>
    </div>
  </header>
</template>

<script setup>
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useAuthStore } from '../stores/auth'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()

const pageTitle = computed(() => route.meta?.title || 'Nitya CloudTech Sourcing Platform')

function handleLogout() {
  auth.logout()
  router.push('/login')
}
</script>
