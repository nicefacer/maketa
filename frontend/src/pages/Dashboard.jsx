import React, { useState, useEffect } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { projectsAPI, metricsAPI } from '../services/api'
import { Plus, Play, Pause, Square, Trash2, BarChart3, Video, Mail } from 'lucide-react'

export default function Dashboard() {
  const navigate = useNavigate()
  const [projects, setProjects] = useState([])
  const [dashboardMetrics, setDashboardMetrics] = useState({})
  const [loading, setLoading] = useState(true)
  const [showCreate, setShowCreate] = useState(false)
  const [filter, setFilter] = useState('all')
  const [form, setForm] = useState({
    name: '',
    project_type: 'email',
    campaign_prompt: '',
    daily_email_volume: 200,
    sending_window_start: '09:00',
    sending_window_end: '21:00',
    video_niche: '',
    target_platforms: 'tiktok,instagram,youtube',
    voice_id: 'en-US-JennyNeural',
    daily_video_target: 1,
    created_by: '',
    enable_calcom: false,
    enable_whatsapp: false,
  })

  useEffect(() => {
    loadData()
  }, [])

  const loadData = async () => {
    try {
      const [projectsRes, dashboardRes] = await Promise.all([
        projectsAPI.getAll(),
        metricsAPI.getDashboard()
      ])
      setProjects(projectsRes.data)
      setDashboardMetrics(dashboardRes.data)
    } catch (error) {
      console.error('Error loading data:', error)
    } finally {
      setLoading(false)
    }
  }

  const filteredProjects = projects.filter(p => {
    if (filter === 'all') return true
    if (filter === 'email') return p.project_type === 'email' || p.project_type === 'hybrid'
    if (filter === 'video') return p.project_type === 'video' || p.project_type === 'hybrid'
    return true
  })

  const handleCreate = async (e) => {
    e.preventDefault()
    try {
      const payload = { ...form }
      if (form.project_type === 'video') {
        delete payload.campaign_prompt
        delete payload.daily_email_volume
        delete payload.sending_window_start
        delete payload.sending_window_end
        delete payload.enable_calcom
        delete payload.enable_whatsapp
      }
      if (form.project_type === 'email') {
        delete payload.video_niche
        delete payload.target_platforms
        delete payload.voice_id
        delete payload.daily_video_target
      }
      const res = await projectsAPI.create(payload)
      setShowCreate(false)
      const target = form.project_type === 'video' ? `/videos/${res.data.id}` : `/project/${res.data.id}`
      navigate(target)
    } catch (error) {
      console.error('Error creating project:', error)
    }
  }

  const handleStart = async (id) => {
    try { await projectsAPI.start(id); loadData() }
    catch (error) { console.error('Error starting project:', error) }
  }

  const handlePause = async (id) => {
    try { await projectsAPI.pause(id); loadData() }
    catch (error) { console.error('Error pausing project:', error) }
  }

  const handleStop = async (id) => {
    try { await projectsAPI.stop(id); loadData() }
    catch (error) { console.error('Error stopping project:', error) }
  }

  const handleDelete = async (id) => {
    if (window.confirm('Are you sure you want to delete this project?')) {
      try { await projectsAPI.delete(id); loadData() }
      catch (error) { console.error('Error deleting project:', error) }
    }
  }

  if (loading) {
    return <div className="flex items-center justify-center h-screen">Loading...</div>
  }

  return (
    <div className="container mx-auto px-4 py-8">
      <div className="flex justify-between items-center mb-8">
        <h1 className="text-3xl font-bold">S8 Outreach Engine</h1>
        <div className="flex gap-3">
          <button onClick={() => navigate('/videos')} className="flex items-center gap-2 bg-purple-600 text-white px-4 py-2 rounded-lg hover:bg-purple-700">
            <Video size={20} />
            Video Projects
          </button>
          <button onClick={() => setShowCreate(true)} className="flex items-center gap-2 bg-blue-600 text-white px-4 py-2 rounded-lg hover:bg-blue-700">
            <Plus size={20} />
            New Project
          </button>
        </div>
      </div>

      {/* Global Dashboard Metrics */}
      <div className="grid grid-cols-1 md:grid-cols-4 gap-4 mb-8">
        <div className="bg-white p-6 rounded-lg shadow">
          <h3 className="text-gray-500 text-sm">Active Projects</h3>
          <p className="text-2xl font-bold">{dashboardMetrics.active_projects || 0}</p>
        </div>
        <div className="bg-white p-6 rounded-lg shadow">
          <h3 className="text-gray-500 text-sm">Total Leads</h3>
          <p className="text-2xl font-bold">{dashboardMetrics.total_leads || 0}</p>
        </div>
        <div className="bg-white p-6 rounded-lg shadow">
          <h3 className="text-gray-500 text-sm">Emails Sent</h3>
          <p className="text-2xl font-bold">{dashboardMetrics.total_emails_sent || 0}</p>
        </div>
        <div className="bg-white p-6 rounded-lg shadow">
          <h3 className="text-gray-500 text-sm">Videos Created</h3>
          <p className="text-2xl font-bold">{dashboardMetrics.total_videos || 0}</p>
        </div>
      </div>

      {/* Filter Tabs */}
      <div className="flex gap-2 mb-4">
        {['all', 'email', 'video'].map(t => (
          <button
            key={t}
            onClick={() => setFilter(t)}
            className={`px-4 py-2 rounded-lg text-sm font-medium flex items-center gap-1 ${
              filter === t ? 'bg-blue-600 text-white' : 'bg-white text-gray-600 hover:bg-gray-100'
            }`}
          >
            {t === 'email' && <Mail size={16} />}
            {t === 'video' && <Video size={16} />}
            {t.charAt(0).toUpperCase() + t.slice(1)}
          </button>
        ))}
      </div>

      {/* Projects List */}
      <div className="bg-white rounded-lg shadow">
        <div className="p-6 border-b">
          <h2 className="text-xl font-semibold">Projects ({filteredProjects.length})</h2>
        </div>
        <div className="divide-y">
          {filteredProjects.map((project) => (
            <div key={project.id} className="p-6 flex items-center justify-between hover:bg-gray-50">
              <div className="flex-1">
                <Link
                  to={project.project_type === 'video' ? `/videos/${project.id}` : `/project/${project.id}`}
                  className="text-lg font-semibold hover:text-blue-600"
                >
                  {project.name}
                </Link>
                <div className="flex items-center gap-3 mt-1 text-sm">
                  <span className={`px-2 py-0.5 rounded text-xs font-medium ${
                    project.project_type === 'video' ? 'bg-purple-100 text-purple-700' :
                    project.project_type === 'hybrid' ? 'bg-indigo-100 text-indigo-700' :
                    'bg-blue-100 text-blue-700'
                  }`}>
                    {project.project_type}
                  </span>
                  <span className={`px-2 py-0.5 rounded ${
                    project.status === 'active' ? 'bg-green-100 text-green-800' :
                    project.status === 'paused' ? 'bg-yellow-100 text-yellow-800' :
                    project.status === 'stopped' ? 'bg-red-100 text-red-800' :
                    'bg-gray-100 text-gray-800'
                  }`}>
                    {project.status}
                  </span>
                  {(project.project_type === 'email' || project.project_type === 'hybrid') && (
                    <span className="text-gray-500">{project.daily_email_volume} emails/day</span>
                  )}
                  {(project.project_type === 'video' || project.project_type === 'hybrid') && (
                    <span className="text-gray-500">{project.daily_video_target || 1} videos/day</span>
                  )}
                </div>
              </div>
              <div className="flex items-center gap-2">
                <Link
                  to={project.project_type === 'video' ? `/videos/${project.id}` : `/project/${project.id}`}
                  className="p-2 text-gray-600 hover:text-blue-600"
                  title="View Details"
                >
                  <BarChart3 size={20} />
                </Link>
                {project.status === 'active' && (
                  <button onClick={() => handlePause(project.id)} className="p-2 text-gray-600 hover:text-yellow-600" title="Pause">
                    <Pause size={20} />
                  </button>
                )}
                {project.status === 'paused' && (
                  <button onClick={() => handleStart(project.id)} className="p-2 text-gray-600 hover:text-green-600" title="Start">
                    <Play size={20} />
                  </button>
                )}
                {project.status !== 'stopped' && (
                  <button onClick={() => handleStop(project.id)} className="p-2 text-gray-600 hover:text-red-600" title="Stop">
                    <Square size={20} />
                  </button>
                )}
                <button onClick={() => handleDelete(project.id)} className="p-2 text-gray-600 hover:text-red-600" title="Delete">
                  <Trash2 size={20} />
                </button>
              </div>
            </div>
          ))}
          {filteredProjects.length === 0 && (
            <div className="p-12 text-center text-gray-500">
              No {filter !== 'all' ? filter : ''} projects yet. Create your first project to get started.
            </div>
          )}
        </div>
      </div>

      {/* Create Project Modal */}
      {showCreate && (
        <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50">
          <div className="bg-white rounded-lg shadow-xl p-8 w-full max-w-lg mx-4">
            <h2 className="text-xl font-semibold mb-6">Create New Project</h2>
            <form onSubmit={handleCreate}>
              <div className="space-y-4">
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">Project Name</label>
                  <input type="text" required value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })}
                    className="w-full border rounded-lg px-3 py-2" placeholder="e.g. REI Outreach Q3" />
                </div>

                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">Project Type</label>
                  <div className="grid grid-cols-3 gap-2">
                    {['email', 'video', 'hybrid'].map(t => (
                      <button key={t} type="button"
                        onClick={() => setForm({ ...form, project_type: t })}
                        className={`px-3 py-2 rounded-lg border text-sm font-medium ${
                          form.project_type === t
                            ? 'bg-blue-600 text-white border-blue-600'
                            : 'bg-white text-gray-700 border-gray-300 hover:bg-gray-50'
                        }`}
                      >
                        {t.charAt(0).toUpperCase() + t.slice(1)}
                      </button>
                    ))}
                  </div>
                </div>

                {(form.project_type === 'email' || form.project_type === 'hybrid') && (
                  <>
                    <div>
                      <label className="block text-sm font-medium text-gray-700 mb-1">Campaign Prompt</label>
                      <textarea required rows={3} value={form.campaign_prompt}
                        onChange={(e) => setForm({ ...form, campaign_prompt: e.target.value })}
                        className="w-full border rounded-lg px-3 py-2"
                        placeholder="Describe your target audience..." />
                    </div>
                    <div className="grid grid-cols-2 gap-4">
                      <div>
                        <label className="block text-sm font-medium text-gray-700 mb-1">Emails/Day (200-390)</label>
                        <input type="number" required min={200} max={390} value={form.daily_email_volume}
                          onChange={(e) => setForm({ ...form, daily_email_volume: parseInt(e.target.value) })}
                          className="w-full border rounded-lg px-3 py-2" />
                      </div>
                      <div>
                        <label className="block text-sm font-medium text-gray-700 mb-1">Your Email</label>
                        <input type="email" required value={form.created_by}
                          onChange={(e) => setForm({ ...form, created_by: e.target.value })}
                          className="w-full border rounded-lg px-3 py-2" placeholder="you@email.com" />
                      </div>
                    </div>
                    <div className="grid grid-cols-2 gap-4">
                      <div>
                        <label className="block text-sm font-medium text-gray-700 mb-1">Window Start</label>
                        <input type="time" required value={form.sending_window_start}
                          onChange={(e) => setForm({ ...form, sending_window_start: e.target.value })}
                          className="w-full border rounded-lg px-3 py-2" />
                      </div>
                      <div>
                        <label className="block text-sm font-medium text-gray-700 mb-1">Window End</label>
                        <input type="time" required value={form.sending_window_end}
                          onChange={(e) => setForm({ ...form, sending_window_end: e.target.value })}
                          className="w-full border rounded-lg px-3 py-2" />
                      </div>
                    </div>
                    <div className="flex items-center gap-3">
                      <input type="checkbox" id="enable-calcom" checked={form.enable_calcom}
                        onChange={(e) => setForm({ ...form, enable_calcom: e.target.checked })} className="w-4 h-4" />
                      <label htmlFor="enable-calcom" className="text-sm font-medium text-gray-700">Enable Cal.com booking link in emails</label>
                    </div>
                    <div className="flex items-center gap-3">
                      <input type="checkbox" id="enable-whatsapp" checked={form.enable_whatsapp}
                        onChange={(e) => setForm({ ...form, enable_whatsapp: e.target.checked })} className="w-4 h-4" />
                      <label htmlFor="enable-whatsapp" className="text-sm font-medium text-gray-700">Enable WhatsApp outreach</label>
                    </div>
                  </>
                )}

                {(form.project_type === 'video' || form.project_type === 'hybrid') && (
                  <>
                    <div>
                      <label className="block text-sm font-medium text-gray-700 mb-1">Video Niche</label>
                      <input type="text" value={form.video_niche}
                        onChange={(e) => setForm({ ...form, video_niche: e.target.value })}
                        className="w-full border rounded-lg px-3 py-2"
                        placeholder="e.g. real estate investing, section 8" />
                    </div>
                    <div className="grid grid-cols-2 gap-4">
                      <div>
                        <label className="block text-sm font-medium text-gray-700 mb-1">Target Platforms</label>
                        <input type="text" value={form.target_platforms}
                          onChange={(e) => setForm({ ...form, target_platforms: e.target.value })}
                          className="w-full border rounded-lg px-3 py-2" />
                      </div>
                      <div>
                        <label className="block text-sm font-medium text-gray-700 mb-1">Videos/Day</label>
                        <input type="number" min={1} max={10} value={form.daily_video_target}
                          onChange={(e) => setForm({ ...form, daily_video_target: parseInt(e.target.value) })}
                          className="w-full border rounded-lg px-3 py-2" />
                      </div>
                    </div>
                    <div>
                      <label className="block text-sm font-medium text-gray-700 mb-1">Your Email</label>
                      <input type="email" required value={form.created_by}
                        onChange={(e) => setForm({ ...form, created_by: e.target.value })}
                        className="w-full border rounded-lg px-3 py-2" placeholder="you@email.com" />
                    </div>
                  </>
                )}
              </div>
              <div className="flex justify-end gap-3 mt-6">
                <button type="button" onClick={() => setShowCreate(false)}
                  className="px-4 py-2 text-gray-600 hover:text-gray-800">Cancel</button>
                <button type="submit"
                  className="px-4 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700">Create Project</button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  )
}
