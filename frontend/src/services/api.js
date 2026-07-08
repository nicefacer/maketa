import axios from 'axios'

const API_BASE_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000'

const api = axios.create({
  baseURL: API_BASE_URL,
  headers: { 'Content-Type': 'application/json' },
})

// Attach the bearer token to every request
api.interceptors.request.use((config) => {
  const token = localStorage.getItem('token')
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})

// On auth failure, clear the session and bounce to login
api.interceptors.response.use(
  (res) => res,
  (error) => {
    if (error.response && error.response.status === 401) {
      localStorage.removeItem('token')
      localStorage.removeItem('user')
      if (!window.location.pathname.startsWith('/login')) {
        window.location.href = '/login'
      }
    }
    return Promise.reject(error)
  }
)

export const authAPI = {
  login: (email, password) => api.post('/api/auth/login', { email, password }),
  register: (email, password, name) => api.post('/api/auth/register', { email, password, name }),
  me: () => api.get('/api/auth/me'),
}

export function getStoredUser() {
  try { return JSON.parse(localStorage.getItem('user') || 'null') } catch { return null }
}

export function logout() {
  localStorage.removeItem('token')
  localStorage.removeItem('user')
  window.location.href = '/login'
}

export const projectsAPI = {
  getAll: () => api.get('/api/projects'),
  get: (id) => api.get(`/api/projects/${id}`),
  create: (data) => api.post('/api/projects', data),
  update: (id, data) => api.put(`/api/projects/${id}`, data),
  start: (id) => api.post(`/api/projects/${id}/start`),
  pause: (id) => api.post(`/api/projects/${id}/pause`),
  stop: (id) => api.post(`/api/projects/${id}/stop`),
  delete: (id) => api.delete(`/api/projects/${id}`),
  scrape: (id) => api.post(`/api/projects/${id}/scrape`),
  send: (id) => api.post(`/api/projects/${id}/send`),
}

export const metricsAPI = {
  getProjectMetrics: (id) => api.get(`/api/projects/${id}/metrics`),
  getSourceMetrics: (id) => api.get(`/api/projects/${id}/metrics/by-source`),
  getTimelineMetrics: (id, days = 30) => api.get(`/api/projects/${id}/metrics/timeline?days=${days}`),
  getDashboard: () => api.get('/api/dashboard'),
}

export const leadsAPI = {
  list: (projectId) => api.get(`/api/projects/${projectId}/leads`),
  get: (leadId) => api.get(`/api/leads/${leadId}`),
  delete: (leadId) => api.delete(`/api/leads/${leadId}`),
  resend: (leadId) => api.post(`/api/leads/${leadId}/resend`),
}

export const repliesAPI = {
  getProjectReplies: (id) => api.get(`/api/replies/project/${id}`),
  getUntaggedReplies: (id) => api.get(`/api/replies/project/${id}/untagged`),
  get: (id) => api.get(`/api/replies/${id}`),
  update: (id, data) => api.put(`/api/replies/${id}`, data),
}

export const emailLogsAPI = {
  list: (projectId, limit = 100, offset = 0) => api.get(`/api/projects/${projectId}/email-logs?limit=${limit}&offset=${offset}`),
}

export const errorLogsAPI = {
  list: (projectId, severity = null, limit = 100) => {
    let url = `/api/projects/${projectId}/error-logs?limit=${limit}`
    if (severity) url += `&severity=${severity}`
    return api.get(url)
  },
  resolve: (errorId, notes) => api.put(`/api/error-logs/${errorId}/resolve`, { resolution_notes: notes }),
}

export const suppressionAPI = {
  list: () => api.get('/api/suppression-list'),
}

export const verificationAPI = {
  verifyEmail: (email) => api.post(`/api/verify-email?email=${encodeURIComponent(email)}`),
}

export const configAPI = {
  getConfig: () => api.get('/api/config'),
}

export const socialAPI = {
  // Distribution is via self-hosted Postiz; this verifies the round-trip.
  testPost: (projectId, videoId) => api.post(`/api/projects/${projectId}/social/test-post${videoId ? `?video_id=${videoId}` : ''}`),
}

export const videosAPI = {
  getTopics: (projectId, used) => api.get(`/api/projects/${projectId}/videos/topics`, { params: { used } }),
  getUnusedTopics: (projectId, limit = 10) => api.get(`/api/projects/${projectId}/videos/topics/unused?limit=${limit}`),
  list: (projectId, status) => api.get(`/api/projects/${projectId}/videos`, { params: { status } }),
  listAll: () => api.get('/api/videos/all'),
  get: (projectId, videoId) => api.get(`/api/projects/${projectId}/videos/${videoId}`),
  getPerformance: (projectId, videoId) => api.get(`/api/projects/${projectId}/videos/${videoId}/performance`),
  generate: (projectId) => api.post(`/api/projects/${projectId}/videos/generate`),
  health: () => api.get('/api/videos/health'),
  renderSample: (projectId, post = false) => api.post(`/api/projects/${projectId}/videos/render-sample?post=${post}`),
}

export const grantsAPI = {
  sources: () => api.get('/api/grants/sources'),
  search: (data) => api.post('/api/grants/search', data),
  list: (params) => api.get('/api/grants', { params }),
  latestSearch: () => api.get('/api/grants/searches/latest'),
  update: (id, data) => api.put(`/api/grants/${encodeURIComponent(id)}`, data),
  detail: (id, refresh = false) => api.get(`/api/grants/${encodeURIComponent(id)}/detail`, { params: { refresh } }),
}

export default api
