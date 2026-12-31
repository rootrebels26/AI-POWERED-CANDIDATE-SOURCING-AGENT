<template>
  <div>
    <LoadingState v-if="loading" />
    <template v-else-if="job">
      <div class="card p-3 mb-3">
        <div class="d-flex justify-content-between align-items-start">
          <div>
            <h5 class="fw-bold mb-1">{{ job.job_title }}</h5>
            <p class="small text-muted mb-2">{{ job.company }} · {{ job.required_category }} · {{ job.min_experience }}-{{ job.max_experience }} yrs</p>
          </div>
          <button class="btn btn-sm btn-primary" @click="recalculate">Recalculate Matches</button>
        </div>
        <p class="small mb-2">{{ job.job_description }}</p>
        <div>
          <SkillBadge v-for="sk in job.required_skills" :key="sk" :skill="sk" />
        </div>
      </div>

      <div class="card p-3">
        <h6 class="fw-semibold mb-3">Ranked Candidate Matches ({{ matches.length }})</h6>
        <EmptyState v-if="!matches.length" title="No matches yet" message="Click Recalculate Matches to score candidates." />
        <div v-else class="table-responsive">
          <table class="table table-hover align-middle mb-0">
            <thead>
              <tr>
                <th>Candidate</th>
                <th>Score</th>
                <th>Matched Skills</th>
                <th>Missing Skills</th>
                <th>Explanation</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="m in matches" :key="m.candidate_id">
                <td>
                  <router-link :to="`/candidates/${m.candidate_id}`" class="fw-semibold text-decoration-none">
                    {{ m.full_name }}
                  </router-link>
                  <div class="small text-muted">{{ m.current_job_title }} · {{ m.experience_years }} yrs</div>
                </td>
                <td><MatchScore :score="m.match_score" show-label /></td>
                <td><SkillBadge v-for="sk in m.matched_skills" :key="sk" :skill="sk" variant="matched" /></td>
                <td><SkillBadge v-for="sk in m.missing_skills" :key="sk" :skill="sk" variant="missing" /></td>
                <td class="small text-muted">{{ m.explanation }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </template>
  </div>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import api from '../api/client'
import SkillBadge from '../components/SkillBadge.vue'
import MatchScore from '../components/MatchScore.vue'
import LoadingState from '../components/LoadingState.vue'
import EmptyState from '../components/EmptyState.vue'

const route = useRoute()
const loading = ref(true)
const job = ref(null)
const matches = ref([])

async function load() {
  loading.value = true
  try {
    const { data } = await api.get(`/jobs/${route.params.id}`)
    job.value = data.job
    matches.value = data.matches
  } finally {
    loading.value = false
  }
}

async function recalculate() {
  await api.post(`/jobs/${route.params.id}/match`)
  await load()
}

onMounted(load)
</script>
