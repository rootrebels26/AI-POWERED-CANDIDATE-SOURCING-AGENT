<template>
  <aside class="sidebar d-flex flex-column bg-white border-end" :class="{ collapsed }">
    <div class="p-3 border-bottom d-flex align-items-center justify-content-between">
      <div class="d-flex align-items-center gap-2 overflow-hidden">
        <span class="badge bg-primary rounded-2 px-2 py-2 fw-bold">NC</span>
        <div v-if="!collapsed" class="text-truncate">
          <div class="fw-bold text-dark small">Nitya CloudTech</div>
          <div class="text-muted" style="font-size: 0.72rem">Candidate Sourcing AI</div>
        </div>
      </div>
      <button class="btn btn-sm btn-light border" @click="$emit('toggle')" title="Toggle sidebar">
        <i class="bi" :class="collapsed ? 'bi-chevron-right' : 'bi-chevron-left'"></i>
      </button>
    </div>

    <nav class="nav flex-column p-2 gap-1 flex-grow-1 overflow-auto">
      <router-link
        v-for="item in navItems"
        :key="item.to"
        :to="item.to"
        class="nav-link d-flex align-items-center gap-2 rounded-2 px-3 py-2 text-dark"
        active-class="active-nav"
      >
        <i class="bi" :class="item.icon"></i>
        <span v-if="!collapsed" class="small fw-medium">{{ item.label }}</span>
      </router-link>
    </nav>

    <div class="p-2 border-top small text-muted text-center" v-if="!collapsed">
      <span>Zero-Cost Local AI Active</span>
    </div>
  </aside>
</template>

<script setup>
import { computed } from 'vue'
import { useAuthStore } from '../stores/auth'

defineProps({
  collapsed: { type: Boolean, default: false },
})
defineEmits(['toggle'])

const auth = useAuthStore()

const navItems = computed(() => {
  const items = [
    { to: '/dashboard', label: 'Dashboard', icon: 'bi-speedometer2' },
    { to: '/search', label: 'Candidate Search', icon: 'bi-search' },
    { to: '/candidates', label: 'Candidates', icon: 'bi-people' },
    { to: '/import', label: 'Import & Discovery', icon: 'bi-cloud-arrow-down' },
    { to: '/resumes', label: 'Resume Upload', icon: 'bi-file-earmark-person' },
    { to: '/jobs', label: 'Job Requirements', icon: 'bi-briefcase' },
    { to: '/shortlist', label: 'Shortlist', icon: 'bi-star' },
    { to: '/outreach', label: 'Outreach Approvals', icon: 'bi-envelope-check' },
    { to: '/export/excel', label: 'Excel / CSV Export', icon: 'bi-file-earmark-excel' },
    { to: '/export/google-sheets', label: 'Google Sheets Export', icon: 'bi-table' },
    { to: '/history', label: 'Search History', icon: 'bi-clock-history' },
    { to: '/integrations', label: 'Integrations', icon: 'bi-plug' },
    { to: '/settings', label: 'Settings', icon: 'bi-gear' },
  ]
  if (auth.isAdmin) {
    items.push({ to: '/users', label: 'User Management', icon: 'bi-shield-lock' })
  }
  return items
})
</script>

<style scoped>
.sidebar {
  width: 245px;
  min-height: 100vh;
  transition: width 0.2s ease;
}
.sidebar.collapsed {
  width: 70px;
}
.nav-link:hover {
  background-color: #f1f5f9;
}
.active-nav {
  background-color: #eff6ff !important;
  color: #1e40af !important;
  font-weight: 600;
}
</style>
