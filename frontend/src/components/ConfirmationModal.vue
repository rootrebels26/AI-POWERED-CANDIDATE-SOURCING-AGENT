<template>
  <div v-if="show" class="modal d-block" tabindex="-1" style="background: rgba(15, 23, 42, 0.45)">
    <div class="modal-dialog modal-dialog-centered">
      <div class="modal-content">
        <div class="modal-header">
          <h6 class="modal-title fw-semibold">{{ title }}</h6>
          <button type="button" class="btn-close" @click="$emit('cancel')"></button>
        </div>
        <div class="modal-body">
          <p class="mb-0 small text-secondary">{{ message }}</p>
        </div>
        <div class="modal-footer">
          <button type="button" class="btn btn-sm btn-light border" @click="$emit('cancel')">Cancel</button>
          <button type="button" class="btn btn-sm" :class="confirmClass" @click="$emit('confirm')">
            {{ confirmText }}
          </button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
defineProps({
  show: { type: Boolean, default: false },
  title: { type: String, default: 'Confirm Action' },
  message: { type: String, default: 'Are you sure you want to proceed?' },
  confirmText: { type: String, default: 'Confirm' },
  confirmClass: { type: String, default: 'btn-danger' },
})
defineEmits(['confirm', 'cancel'])
</script>
