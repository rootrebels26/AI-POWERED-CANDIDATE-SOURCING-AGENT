<template>
  <span class="badge rounded-pill" :class="cls">{{ status }}</span>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  status: { type: String, default: 'Unverified' },
})

const cls = computed(() => {
  const s = (props.status || '').toLowerCase()
  if (['verified', 'connected', 'approved', 'shortlisted', 'selected', 'granted', 'open'].includes(s)) {
    return 'bg-success-subtle text-success border border-success-subtle'
  }
  if (['risky', 'pending approval', 'under review', 'on hold', 'pending', 'quota exhausted'].includes(s)) {
    return 'bg-warning-subtle text-warning-emphasis border border-warning-subtle'
  }
  if (['invalid', 'rejected', 'authentication failed', 'closed'].includes(s)) {
    return 'bg-danger-subtle text-danger border border-danger-subtle'
  }
  return 'bg-secondary-subtle text-secondary border border-secondary-subtle'
})
</script>
