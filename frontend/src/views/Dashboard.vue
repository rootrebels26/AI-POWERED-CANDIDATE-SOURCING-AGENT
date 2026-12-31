<template>
  <div>
    <LoadingState v-if="loading" message="Loading recruitment analytics..." />
    <ErrorState v-else-if="error" :message="error" retryable @retry="loadData" />

    <template v-else>
      <!-- KPI Cards -->
      <div class="row g-3 mb-4">
        <div v-for="card in kpiCards" :key="card.label" class="col-6 col-md-3">
          <div class="card p-3 h-100">
            <div class="d-flex justify-content-between align-items-center mb-1">
              <span class="small text-muted">{{ card.label }}</span>
              <i class="bi fs-5 text-primary" :class="card.icon"></i>
            </div>
            <div class="fs-4 fw-bold text-dark">{{ card.value }}</div>
          </div>
        </div>
      </div>

      <!-- Charts -->
      <div class="row g-3">
        <div class="col-md-6">
          <div class="card p-3 h-100">
            <h6 class="fw-semibold mb-3">Candidates by Role Category</h6>
            <canvas ref="roleChartRef" height="180"></canvas>
          </div>
        </div>
        <div class="col-md-6">
          <div class="card p-3 h-100">
            <h6 class="fw-semibold mb-3">Top Cities</h6>
            <canvas ref="cityChartRef" height="180"></canvas>
          </div>
        </div>
        <div class="col-md-6">
          <div class="card p-3 h-100">
            <h6 class="fw-semibold mb-3">Top Technical Skills</h6>
            <canvas ref="skillChartRef" height="200"></canvas>
          </div>
        </div>
        <div class="col-md-6">
          <div class="card p-3 h-100">
            <h6 class="fw-semibold mb-3">Experience Distribution & Sources</h6>
            <canvas ref="expChartRef" height="200"></canvas>
          </div>
        </div>
        <div class="col-md-6">
          <div class="card p-3 h-100">
            <h6 class="fw-semibold mb-3">Candidate Source Distribution</h6>
            <canvas ref="sourceChartRef" height="180"></canvas>
          </div>
        </div>
        <div class="col-md-6">
          <div class="card p-3 h-100">
            <h6 class="fw-semibold mb-3">Weekly Candidate Growth & Shortlist</h6>
            <canvas ref="weeklyChartRef" height="180"></canvas>
          </div>
        </div>
      </div>
    </template>
  </div>
</template>

<script setup>
import { computed, nextTick, onMounted, ref } from 'vue'
import { Chart, registerables } from 'chart.js'
import api from '../api/client'
import LoadingState from '../components/LoadingState.vue'
import ErrorState from '../components/ErrorState.vue'

Chart.register(...registerables)

const loading = ref(true)
const error = ref('')
const overview = ref({})
const analytics = ref({})

const roleChartRef = ref(null)
const cityChartRef = ref(null)
const skillChartRef = ref(null)
const expChartRef = ref(null)
const sourceChartRef = ref(null)
const weeklyChartRef = ref(null)

const kpiCards = computed(() => [
  { label: 'Total Candidates', value: overview.value.total_candidates ?? 0, icon: 'bi-people' },
  { label: 'Data Analysts', value: overview.value.data_analysts ?? 0, icon: 'bi-bar-chart' },
  { label: 'Data Engineers', value: overview.value.data_engineers ?? 0, icon: 'bi-hdd-network' },
  { label: 'Excellent Matches (85+)', value: overview.value.excellent_matches ?? 0, icon: 'bi-award' },
  { label: 'Strong Matches (70-84)', value: overview.value.strong_matches ?? 0, icon: 'bi-check2-circle' },
  { label: 'Verified Profiles', value: overview.value.verified_profiles ?? 0, icon: 'bi-patch-check' },
  { label: 'Shortlisted', value: overview.value.shortlisted_candidates ?? 0, icon: 'bi-star' },
  { label: 'New (7 Days)', value: overview.value.new_candidates ?? 0, icon: 'bi-person-plus' },
])

function makeBarChart(canvas, items, label, color = '#2563eb') {
  if (!canvas) return
  new Chart(canvas, {
    type: 'bar',
    data: {
      labels: (items || []).map((x) => x.label),
      datasets: [{ label, data: (items || []).map((x) => x.count), backgroundColor: color, borderRadius: 4 }],
    },
    options: { responsive: true, plugins: { legend: { display: false } }, scales: { y: { beginAtZero: true } } },
  })
}

async function loadData() {
  loading.value = true
  error.value = ''
  try {
    const [ov, an] = await Promise.all([
      api.get('/dashboard/overview'),
      api.get('/dashboard/analytics'),
    ])
    overview.value = ov.data
    analytics.value = an.data
    loading.value = false
    await nextTick()
    makeBarChart(roleChartRef.value, analytics.value.by_role, 'Roles', '#1e40af')
    makeBarChart(cityChartRef.value, analytics.value.by_city, 'Cities', '#2563eb')
    makeBarChart(skillChartRef.value, analytics.value.by_skill, 'Skills', '#0284c7')
    makeBarChart(expChartRef.value, analytics.value.experience_distribution, 'Experience', '#0d9488')
    makeBarChart(sourceChartRef.value, analytics.value.by_source, 'Sources', '#4f46e5')
    makeBarChart(weeklyChartRef.value, analytics.value.weekly_growth, 'Weekly Growth', '#16a34a')
  } catch (err) {
    error.value = err.response?.data?.detail || 'Failed to load dashboard metrics'
    loading.value = false
  }
}

onMounted(loadData)
</script>
