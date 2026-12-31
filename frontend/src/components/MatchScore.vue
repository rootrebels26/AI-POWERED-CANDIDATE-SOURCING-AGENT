<template>
  <div class="d-inline-flex align-items-center gap-2">
    <span class="badge rounded-pill px-2 py-1" :class="scoreClass">
      {{ Number(score || 0).toFixed(1) }}%
    </span>
    <span v-if="showLabel" class="small text-muted">{{ label }}</span>
  </div>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  score: { type: Number, default: 0 },
  showLabel: { type: Boolean, default: false },
})

const label = computed(() => {
  const s = Number(props.score || 0)
  if (s >= 85) return 'Excellent Match'
  if (s >= 70) return 'Strong Match'
  if (s >= 50) return 'Potential Match'
  return 'Low Match'
})

const scoreClass = computed(() => {
  const s = Number(props.score || 0)
  if (s >= 85) return 'bg-success text-white'
  if (s >= 70) return 'bg-primary text-white'
  if (s >= 50) return 'bg-warning text-dark'
  return 'bg-secondary-subtle text-secondary'
})
</script>
