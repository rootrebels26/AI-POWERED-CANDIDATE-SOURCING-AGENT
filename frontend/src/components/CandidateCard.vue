<template>
  <div class="card p-3 h-100">
    <div class="d-flex justify-content-between align-items-start mb-2">
      <div>
        <router-link :to="`/candidates/${candidate.id}`" class="fw-semibold text-decoration-none text-dark">
          {{ candidate.full_name }}
        </router-link>
        <div class="small text-muted">{{ candidate.current_job_title || 'Title not specified' }}</div>
      </div>
      <MatchScore :score="candidate.match_score" />
    </div>
    <div class="small text-muted mb-2">
      <span v-if="candidate.current_company"><i class="bi bi-building me-1"></i>{{ candidate.current_company }} · </span>
      <span><i class="bi bi-geo-alt me-1"></i>{{ candidate.current_location || 'India' }} · </span>
      <span>{{ candidate.experience_years }} yrs</span>
    </div>
    <div class="mb-2">
      <SkillBadge v-for="sk in (candidate.skills || []).slice(0, 6)" :key="sk" :skill="sk" />
    </div>
    <div class="mt-auto d-flex justify-content-between align-items-center pt-2 border-top">
      <StatusBadge :status="candidate.verification_status" />
      <div class="d-flex gap-1">
        <button class="btn btn-sm btn-outline-primary" @click="$emit('shortlist', candidate.id)">Shortlist</button>
        <router-link :to="`/candidates/${candidate.id}`" class="btn btn-sm btn-light border">View</router-link>
      </div>
    </div>
  </div>
</template>

<script setup>
import MatchScore from './MatchScore.vue'
import SkillBadge from './SkillBadge.vue'
import StatusBadge from './StatusBadge.vue'

defineProps({
  candidate: { type: Object, required: true },
})
defineEmits(['shortlist'])
</script>
