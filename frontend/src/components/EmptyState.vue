<template>
  <div class="text-center py-5 px-3 bg-light rounded-3 border">
    <i class="bi bi-inbox fs-1 text-muted d-block mb-2"></i>
    <h6 class="fw-semibold text-dark mb-1">{{ title }}</h6>
    <p class="small text-muted mb-3">{{ message }}</p>
    <slot></slot>
  </div>
</template>

<script setup>
defineProps({
  title: { type: String, default: 'No records found' },
  message: { type: String, default: 'Try adjusting your filters or adding new records.' },
})
</script>
