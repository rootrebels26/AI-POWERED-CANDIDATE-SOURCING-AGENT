import { createRouter, createWebHistory } from 'vue-router'
import { useAuthStore } from '../stores/auth'

import Login from '../views/Login.vue'
import Dashboard from '../views/Dashboard.vue'
import CandidateSearch from '../views/CandidateSearch.vue'
import Candidates from '../views/Candidates.vue'
import CandidateDetails from '../views/CandidateDetails.vue'
import CandidateImport from '../views/CandidateImport.vue'
import ResumeUpload from '../views/ResumeUpload.vue'
import JobRequirements from '../views/JobRequirements.vue'
import JobDetails from '../views/JobDetails.vue'
import Shortlist from '../views/Shortlist.vue'
import Integrations from '../views/Integrations.vue'
import GoogleSheetsExport from '../views/GoogleSheetsExport.vue'
import ExcelExport from '../views/ExcelExport.vue'
import SearchHistory from '../views/SearchHistory.vue'
import Settings from '../views/Settings.vue'
import UserManagement from '../views/UserManagement.vue'
import CandidateApply from '../views/CandidateApply.vue'
import OutreachApprovals from '../views/OutreachApprovals.vue'

const routes = [
  { path: '/', redirect: '/dashboard' },
  { path: '/login', component: Login, meta: { public: true, title: 'Sign In' } },
  { path: '/apply', component: CandidateApply, meta: { public: true, title: 'Candidate Application' } },
  { path: '/dashboard', component: Dashboard, meta: { title: 'Recruitment Dashboard' } },
  { path: '/search', component: CandidateSearch, meta: { title: 'Candidate Search' } },
  { path: '/candidates', component: Candidates, meta: { title: 'Candidates' } },
  { path: '/candidates/:id', component: CandidateDetails, meta: { title: 'Candidate Details' } },
  { path: '/import', component: CandidateImport, meta: { title: 'Import & Discovery' } },
  { path: '/resumes', component: ResumeUpload, meta: { title: 'Resume Upload' } },
  { path: '/jobs', component: JobRequirements, meta: { title: 'Job Requirements' } },
  { path: '/jobs/:id', component: JobDetails, meta: { title: 'Job Details & Matches' } },
  { path: '/shortlist', component: Shortlist, meta: { title: 'Shortlist' } },
  { path: '/outreach', component: OutreachApprovals, meta: { title: 'Outreach Approvals' } },
  { path: '/integrations', component: Integrations, meta: { title: 'Integrations' } },
  { path: '/export/google-sheets', component: GoogleSheetsExport, meta: { title: 'Google Sheets Export' } },
  { path: '/export/excel', component: ExcelExport, meta: { title: 'Excel & CSV Export' } },
  { path: '/history', component: SearchHistory, meta: { title: 'Search History' } },
  { path: '/settings', component: Settings, meta: { title: 'Settings' } },
  { path: '/users', component: UserManagement, meta: { title: 'User Management', adminOnly: true } },
]

const router = createRouter({
  history: createWebHistory(),
  routes,
})

router.beforeEach((to) => {
  const auth = useAuthStore()
  if (!to.meta?.public && !auth.isAuthenticated) {
    return '/login'
  }
  if (to.meta?.adminOnly && !auth.isAdmin) {
    return '/dashboard'
  }
  return true
})

export default router
