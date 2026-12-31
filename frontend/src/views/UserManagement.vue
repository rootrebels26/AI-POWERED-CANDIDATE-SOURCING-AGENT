<template>
  <div>
    <h5 class="fw-bold mb-1">User Management</h5>
    <p class="small text-muted mb-3">Manage administrator, recruiter, and viewer accounts.</p>

    <LoadingState v-if="loading" />
    <div v-else class="card p-3">
      <div class="table-responsive">
        <table class="table table-sm align-middle mb-0">
          <thead>
            <tr>
              <th>Name</th>
              <th>Email</th>
              <th>Role</th>
              <th>Status</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="u in users" :key="u.id">
              <td class="fw-medium">{{ u.full_name }}</td>
              <td class="small">{{ u.email }}</td>
              <td>
                <select v-model="u.role" class="form-select form-select-sm" style="width: 130px" @change="updateUser(u)">
                  <option value="admin">admin</option>
                  <option value="recruiter">recruiter</option>
                  <option value="viewer">viewer</option>
                </select>
              </td>
              <td>
                <div class="form-check form-switch">
                  <input v-model="u.is_active" class="form-check-input" type="checkbox" @change="updateUser(u)" />
                </div>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  </div>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import api from '../api/client'
import LoadingState from '../components/LoadingState.vue'

const loading = ref(true)
const users = ref([])

async function load() {
  loading.value = true
  try {
    const { data } = await api.get('/users')
    users.value = data
  } finally {
    loading.value = false
  }
}

async function updateUser(u) {
  await api.put(`/users/${u.id}`, { role: u.role, is_active: u.is_active })
}

onMounted(load)
</script>
