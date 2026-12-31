<template>
  <div>
    <h5 class="fw-bold mb-1">Platform Settings</h5>
    <p class="small text-muted mb-3">Configure AI matching weights and add custom Data Analyst / Data Engineer roles & skills.</p>

    <div class="row g-3">
      <div class="col-md-6">
        <div class="card p-3 h-100">
          <h6 class="fw-semibold mb-3">AI Matching Weights (Total = {{ totalWeight }})</h6>
          <div class="mb-2">
            <label class="form-label small">Required Skill Match</label>
            <input v-model.number="weights.skill_weight" type="number" class="form-control form-control-sm" />
          </div>
          <div class="mb-2">
            <label class="form-label small">Job Title Relevance</label>
            <input v-model.number="weights.title_weight" type="number" class="form-control form-control-sm" />
          </div>
          <div class="mb-2">
            <label class="form-label small">Experience Match</label>
            <input v-model.number="weights.experience_weight" type="number" class="form-control form-control-sm" />
          </div>
          <div class="mb-2">
            <label class="form-label small">Location Match</label>
            <input v-model.number="weights.location_weight" type="number" class="form-control form-control-sm" />
          </div>
          <div class="mb-3">
            <label class="form-label small">Project / Domain Experience</label>
            <input v-model.number="weights.project_weight" type="number" class="form-control form-control-sm" />
          </div>
          <button class="btn btn-sm btn-primary align-self-start" @click="saveWeights">Save Weights</button>
          <span v-if="weightSaved" class="small text-success mt-2">Weights updated!</span>
        </div>
      </div>

      <div class="col-md-6">
        <div class="card p-3 h-100">
          <h6 class="fw-semibold mb-3">Custom Roles & Skills Catalog</h6>
          <form @submit.prevent="addCatalogItem" class="row g-2 mb-3">
            <div class="col-md-4">
              <select v-model="newItem.category" class="form-select form-select-sm">
                <option value="Data Analyst">Data Analyst</option>
                <option value="Data Engineer">Data Engineer</option>
              </select>
            </div>
            <div class="col-md-3">
              <select v-model="newItem.item_type" class="form-select form-select-sm">
                <option value="skill">Skill</option>
                <option value="role">Role</option>
              </select>
            </div>
            <div class="col-md-5 d-flex gap-1">
              <input v-model="newItem.name" class="form-control form-control-sm" placeholder="e.g. dbt, Looker" required />
              <button class="btn btn-sm btn-primary">Add</button>
            </div>
          </form>

          <div v-if="catalog" class="small">
            <div class="mb-2">
              <strong>Data Analyst Skills:</strong>
              <span class="text-muted">{{ catalog['Data Analyst']?.skills.join(', ') }}</span>
            </div>
            <div>
              <strong>Data Engineer Skills:</strong>
              <span class="text-muted">{{ catalog['Data Engineer']?.skills.join(', ') }}</span>
            </div>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import api from '../api/client'

const weights = reactive({
  skill_weight: 35,
  title_weight: 25,
  experience_weight: 20,
  location_weight: 10,
  project_weight: 10,
})
const weightSaved = ref(false)
const catalog = ref(null)
const newItem = reactive({ category: 'Data Engineer', item_type: 'skill', name: '' })

const totalWeight = computed(
  () => weights.skill_weight + weights.title_weight + weights.experience_weight + weights.location_weight + weights.project_weight
)

async function saveWeights() {
  await api.put('/settings/weights', weights)
  weightSaved.value = true
  setTimeout(() => (weightSaved.value = false), 2500)
}

async function addCatalogItem() {
  const { data } = await api.post('/settings/catalog', newItem)
  catalog.value = data
  newItem.name = ''
}

onMounted(async () => {
  const [w, c] = await Promise.all([api.get('/settings/weights'), api.get('/settings/catalog')])
  Object.assign(weights, w.data)
  catalog.value = c.data
})
</script>
