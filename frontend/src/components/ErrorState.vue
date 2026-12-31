<template>
  <div class="alert alert-danger d-flex align-items-center justify-content-between" role="alert">
    <div>
      <i class="bi bi-exclamation-triangle-fill me-2"></i>
      <span>{{ message }}</span>
    </div>
    <button v-if="retryable" class="btn btn-sm btn-outline-danger" @click="$emit('retry')">Retry</button>
  </div>
</template>

<script setup>
defineProps({
  message: { type: String, required: true },
  retryable: { type: Boolean, default: false },
})
defineEmits(['retry'])
</script>
