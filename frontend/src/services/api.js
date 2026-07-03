import axios from 'axios'

const API_BASE_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000'

const api = axios.create({
  baseURL: API_BASE_URL,
  headers: { 'Content-Type': 'application/json' },
})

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
  getAccounts: (projectId) => api.get(`/api/projects/${projectId}/social/accounts`),
  connect: (projectId, data) => api.post(`/api/projects/${projectId}/social/connect`, data),
  disconnect: (projectId, accountId) => api.delete(`/api/projects/${projectId}/social/accounts/${accountId}`),
  post: (projectId, videoId) => api.post(`/api/projects/${projectId}/social/post?video_id=${videoId}`),
}

export const videosAPI = {
  getTopics: (projectId, used) => api.get(`/api/projects/${projectId}/videos/topics`, { params: { used } }),
  getUnusedTopics: (projectId, limit = 10) => api.get(`/api/projects/${projectId}/videos/topics/unused?limit=${limit}`),
  list: (projectId, status) => api.get(`/api/projects/${projectId}/videos`, { params: { status } }),
  listAll: () => api.get('/api/videos/all'),
  get: (projectId, videoId) => api.get(`/api/projects/${projectId}/videos/${videoId}`),
  getPerformance: (projectId, videoId) => api.get(`/api/projects/${projectId}/videos/${videoId}/performance`),
  generate: (projectId) => api.post(`/api/projects/${projectId}/videos/generate`),
}

export default api
