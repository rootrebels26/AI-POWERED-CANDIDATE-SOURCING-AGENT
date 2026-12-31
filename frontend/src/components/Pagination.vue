<template>
  <nav v-if="totalPages > 1" aria-label="Pagination" class="d-flex justify-content-between align-items-center mt-3">
    <span class="small text-muted">Page {{ page }} of {{ totalPages }} ({{ total }} records)</span>
    <ul class="pagination pagination-sm mb-0">
      <li class="page-item" :class="{ disabled: page <= 1 }">
        <button class="page-link" @click="$emit('change', page - 1)" :disabled="page <= 1">Previous</button>
      </li>
      <li
        v-for="p in visiblePages"
        :key="p"
        class="page-item"
        :class="{ active: p === page }"
      >
        <button class="page-link" @click="$emit('change', p)">{{ p }}</button>
      </li>
      <li class="page-item" :class="{ disabled: page >= totalPages }">
        <button class="page-link" @click="$emit('change', page + 1)" :disabled="page >= totalPages">Next</button>
      </li>
    </ul>
  </nav>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  page: { type: Number, required: true },
  totalPages: { type: Number, required: true },
  total: { type: Number, default: 0 },
})
defineEmits(['change'])

const visiblePages = computed(() => {
  const pages = []
  const start = Math.max(1, props.page - 2)
  const end = Math.min(props.totalPages, props.page + 2)
  for (let i = start; i <= end; i++) pages.push(i)
  return pages
})
</script>
