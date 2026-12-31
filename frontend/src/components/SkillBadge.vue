<template>
  <span class="badge rounded-pill fw-normal me-1 mb-1" :class="badgeClass">
    {{ skill }}
  </span>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  skill: { type: String, required: true },
  variant: { type: String, default: 'default' }, // default, matched, missing
})

const badgeClass = computed(() => {
  if (props.variant === 'matched') return 'bg-success-subtle text-success border border-success-subtle'
  if (props.variant === 'missing') return 'bg-danger-subtle text-danger border border-danger-subtle'
  return 'bg-primary-subtle text-primary border border-primary-subtle'
})
</script>
