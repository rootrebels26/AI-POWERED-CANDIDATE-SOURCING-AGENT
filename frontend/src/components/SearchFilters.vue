<template>
  <div class="card p-3 mb-3">
    <div class="row g-2">
      <div class="col-md-3">
        <label class="form-label small text-muted mb-1">Keyword / Name</label>
        <input v-model="local.q" type="text" class="form-control form-control-sm" placeholder="Name, title, company..." />
      </div>
      <div class="col-md-3">
        <label class="form-label small text-muted mb-1">Role Category</label>
        <select v-model="local.category" class="form-select form-select-sm">
          <option value="">All Categories</option>
          <option value="Data Analyst">Data Analyst</option>
          <option value="Data Engineer">Data Engineer</option>
          <option value="Other Technical">Other Technical</option>
        </select>
      </div>
      <div class="col-md-3">
        <label class="form-label small text-muted mb-1">Include ALL Skills (comma-sep)</label>
        <input v-model="local.include_all_skills" type="text" class="form-control form-control-sm" placeholder="Python, SQL, PySpark" />
      </div>
      <div class="col-md-3">
        <label class="form-label small text-muted mb-1">Include ANY Skills</label>
        <input v-model="local.include_any_skills" type="text" class="form-control form-control-sm" placeholder="Power BI, Tableau" />
      </div>

      <div class="col-md-2">
        <label class="form-label small text-muted mb-1">Exclude Skills</label>
        <input v-model="local.exclude_skills" type="text" class="form-control form-control-sm" placeholder="PHP, Java" />
      </div>
      <div class="col-md-2">
        <label class="form-label small text-muted mb-1">Min Exp (yrs)</label>
        <input v-model.number="local.min_experience" type="number" min="0" step="0.5" class="form-control form-control-sm" />
      </div>
      <div class="col-md-2">
        <label class="form-label small text-muted mb-1">Max Exp (yrs)</label>
        <input v-model.number="local.max_experience" type="number" min="0" step="0.5" class="form-control form-control-sm" />
      </div>
      <div class="col-md-2">
        <label class="form-label small text-muted mb-1">City / Location</label>
        <input v-model="local.current_location" type="text" class="form-control form-control-sm" placeholder="Bengaluru, Pune..." />
      </div>
      <div class="col-md-2">
        <label class="form-label small text-muted mb-1">Verification</label>
        <select v-model="local.verification_status" class="form-select form-select-sm">
          <option value="">Any</option>
          <option value="Verified">Verified</option>
          <option value="Unverified">Unverified</option>
          <option value="Risky">Risky</option>
          <option value="Invalid">Invalid</option>
        </select>
      </div>
      <div class="col-md-2 d-flex align-items-end gap-2">
        <button class="btn btn-sm btn-primary flex-grow-1" @click="$emit('apply', { ...local })">
          <i class="bi bi-search me-1"></i>Search
        </button>
        <button class="btn btn-sm btn-light border" @click="reset" title="Reset filters">
          <i class="bi bi-arrow-counterclockwise"></i>
        </button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { reactive } from 'vue'

const emit = defineEmits(['apply', 'reset'])

const local = reactive({
  q: '',
  category: '',
  include_all_skills: '',
  include_any_skills: '',
  exclude_skills: '',
  min_experience: null,
  max_experience: null,
  current_location: '',
  verification_status: '',
})

function reset() {
  Object.assign(local, {
    q: '',
    category: '',
    include_all_skills: '',
    include_any_skills: '',
    exclude_skills: '',
    min_experience: null,
    max_experience: null,
    current_location: '',
    verification_status: '',
  })
  emit('reset')
}
</script>
