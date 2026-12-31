<template>
  <div v-if="isPublicRoute">
    <router-view />
  </div>
  <div v-else class="app-shell">
    <Sidebar :collapsed="sidebarCollapsed" @toggle="sidebarCollapsed = !sidebarCollapsed" />
    <div class="main-content">
      <Navbar />
      <main class="page-container">
        <router-view />
      </main>
    </div>
  </div>
</template>

<script setup>
import { computed, ref } from 'vue'
import { useRoute } from 'vue-router'
import Sidebar from './components/Sidebar.vue'
import Navbar from './components/Navbar.vue'

const route = useRoute()
const sidebarCollapsed = ref(false)
const isPublicRoute = computed(() => Boolean(route.meta?.public))
</script>
