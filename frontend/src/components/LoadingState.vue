<template>
  <div class="text-center py-5">
    <div class="spinner-border text-primary mb-2" role="status"></div>
    <div class="small text-muted">{{ message }}</div>
  </div>
</template>

<script setup>
defineProps({
  message: { type: String, default: 'Loading data...' },
})
</script>
