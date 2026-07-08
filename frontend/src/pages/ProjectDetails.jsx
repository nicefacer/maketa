import React, { useState, useEffect } from 'react'
import { useParams, useNavigate, Link } from 'react-router-dom'
import { projectsAPI, metricsAPI, repliesAPI, configAPI, leadsAPI } from '../services/api'
import {
  ArrowLeft, Play, Pause, Square, Trash2, Settings, BarChart3,
  MessageSquare, TrendingUp, Calendar, MessageCircle, Users, Mail, ExternalLink,
  Search, AlertTriangle, Send, Database
} from 'lucide-react'
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, PieChart, Pie, Cell } from 'recharts'
import { getCalApi } from "@calcom/embed-react"

const COLORS = ['#3b82f6', '#10b981', '#f59e0b', '#ef4444', '#8b5cf6', '#ec4899']

export default function ProjectDetails() {
  const { id } = useParams()
  const navigate = useNavigate()
  const [project, setProject] = useState(null)
  const [metrics, setMetrics] = useState(null)
  const [sourceMetrics, setSourceMetrics] = useState([])
  const [timelineMetrics, setTimelineMetrics] = useState([])
  const [replies, setReplies] = useState([])
  const [leads, setLeads] = useState([])
  const [activeTab, setActiveTab] = useState('overview')
  const [loading, setLoading] = useState(true)
  const [calcomLink, setCalcomLink] = useState('')
  const [showEdit, setShowEdit] = useState(false)
  const [editForm, setEditForm] = useState({})

  useEffect(() => { loadData() }, [id])

  useEffect(() => {
    if (!calcomLink) return
    ;(async function () {
      const cal = await getCalApi({})
      cal("ui", { theme: "dark", styles: { branding: { brandColor: "#000000" } } })
    })()
  }, [calcomLink])

  const loadData = async () => {
    try {
      const [projectRes, metricsRes, sourceRes, timelineRes, repliesRes, configRes, leadsRes] = await Promise.all([
        projectsAPI.get(id),
        metricsAPI.getProjectMetrics(id),
        metricsAPI.getSourceMetrics(id),
        metricsAPI.getTimelineMetrics(id),
        repliesAPI.getProjectReplies(id),
        configAPI.getConfig(),
        leadsAPI.list(id).catch(() => ({ data: [] }))
      ])
      setProject(projectRes.data)
      setMetrics(metricsRes.data)
      setSourceMetrics(sourceRes.data)
      setTimelineMetrics(timelineRes.data)
      setReplies(repliesRes.data)
      setLeads(leadsRes.data || [])
      setCalcomLink(configRes.data.CALCOM_LINK)
      setEditForm({
        name: projectRes.data.name,
        campaign_prompt: projectRes.data.campaign_prompt || '',
        daily_email_volume: projectRes.data.daily_email_volume || 200,
        sending_window_start: projectRes.data.sending_window_start?.substring(0, 5) || '09:00',
        sending_window_end: projectRes.data.sending_window_end?.substring(0, 5) || '21:00',
        sources_config: projectRes.data.sources_config || [],
        email_templates: projectRes.data.email_templates || [],
        physical_address: projectRes.data.physical_address || '',
        provide_urls: (projectRes.data.sources_config || []).some((s) => s.urls && s.urls.length),
        manual_urls: (projectRes.data.sources_config || []).flatMap((s) => s.urls || []).join('\n'),
        enable_calcom: projectRes.data.enable_calcom || false,
        enable_whatsapp: projectRes.data.enable_whatsapp || false,
      })
    } catch (error) {
      console.error('Error loading data:', error)
    } finally {
      setLoading(false)
    }
  }

  const handleStart = async () => { await projectsAPI.start(id); loadData() }
  const handlePause = async () => { await projectsAPI.pause(id); loadData() }
  const handleStop = async () => { await projectsAPI.stop(id); loadData() }
  const handleDelete = async () => {
    if (window.confirm('Delete this project and all its data?')) { await projectsAPI.delete(id); navigate('/') }
  }
  const handleEdit = async (e) => {
    e.preventDefault()
    const payload = { ...editForm }
    // Map the tickbox/URL box back to sources_config; empty = prompt-driven discovery
    if (editForm.provide_urls && (editForm.manual_urls || '').trim()) {
      const urls = editForm.manual_urls.split('\n').map((u) => u.trim()).filter(Boolean)
      payload.sources_config = [{ source_type: 'manual', urls, prompt: editForm.campaign_prompt }]
    } else {
      payload.sources_config = []
    }
    delete payload.provide_urls
    delete payload.manual_urls
    await projectsAPI.update(id, payload)
    setShowEdit(false)
    loadData()
  }

  if (loading) return <div className="flex items-center justify-center h-screen">Loading...</div>
  if (!project) return <div className="flex items-center justify-center h-screen">Project not found</div>

  return (
    <div className="container mx-auto px-4 py-8">
      {/* Header */}
      <div className="flex items-center justify-between mb-6">
        <button onClick={() => navigate('/')} className="flex items-center gap-2 text-gray-600 hover:text-blue-600">
          <ArrowLeft size={20} /> Back to Dashboard
        </button>
        <div className="flex items-center gap-2">
          {project.status !== 'active' && project.status !== 'stopped' && (
            <button onClick={handleStart} className="flex items-center gap-1 bg-green-600 text-white px-3 py-1.5 rounded text-sm hover:bg-green-700">
              <Play size={16} /> Start
            </button>
          )}
          {project.status === 'active' && (
            <button onClick={handlePause} className="flex items-center gap-1 bg-yellow-600 text-white px-3 py-1.5 rounded text-sm hover:bg-yellow-700">
              <Pause size={16} /> Pause
            </button>
          )}
          {project.status !== 'stopped' && (
            <button onClick={handleStop} className="flex items-center gap-1 bg-red-600 text-white px-3 py-1.5 rounded text-sm hover:bg-red-700">
              <Square size={16} /> Stop
            </button>
          )}
          <button onClick={() => setShowEdit(true)} className="flex items-center gap-1 bg-blue-600 text-white px-3 py-1.5 rounded text-sm hover:bg-blue-700">
            <Settings size={16} /> Edit
          </button>
          <button onClick={handleDelete} className="flex items-center gap-1 bg-gray-200 text-gray-600 px-3 py-1.5 rounded text-sm hover:bg-red-100 hover:text-red-600">
            <Trash2 size={16} /> Delete
          </button>
        </div>
      </div>

      {/* Project Info */}
      <div className="mb-8">
        <h1 className="text-3xl font-bold">{project.name}</h1>
        <p className="text-gray-500 mt-2">{project.campaign_prompt}</p>
        <div className="flex items-center gap-4 mt-4 flex-wrap">
          <span className={`px-3 py-1 rounded-full text-sm ${project.status === 'active' ? 'bg-green-100 text-green-800' : project.status === 'paused' ? 'bg-yellow-100 text-yellow-800' : project.status === 'stopped' ? 'bg-red-100 text-red-800' : 'bg-gray-100 text-gray-800'}`}>
            {project.status}
          </span>
          <span className="text-gray-500 text-sm flex items-center gap-1"><Mail size={14} /> {project.daily_email_volume} emails/day</span>
          <span className="text-gray-500 text-sm">{project.sending_window_start?.substring(0, 5)} - {project.sending_window_end?.substring(0, 5)}</span>
          <span className="text-gray-500 text-sm flex items-center gap-1"><Users size={14} /> Leads: {metrics?.leads_scraped || 0}</span>
          {project.enable_calcom && calcomLink && (
            <button data-cal-link={calcomLink.replace('https://cal.com/', '').replace('https://calendly.com/', '')}
              data-cal-config='{"layout":"month_view"}'
              className="flex items-center gap-2 bg-blue-600 text-white px-4 py-2 rounded-lg hover:bg-blue-700 text-sm">
              <Calendar size={16} /> Book a Call
            </button>
          )}
          {project.enable_whatsapp && (
            <span className="flex items-center gap-1 px-3 py-1 bg-green-100 text-green-800 text-sm rounded-full">
              <MessageCircle size={16} /> WhatsApp
            </span>
          )}
        </div>
      </div>

      {/* Action Buttons */}
      {project.status === 'active' && (
        <div className="flex gap-3 mb-6">
          <button onClick={async () => { try { await projectsAPI.scrape(id); loadData() } catch(e) { console.error(e) } }}
            className="flex items-center gap-2 bg-indigo-600 text-white px-4 py-2 rounded-lg text-sm hover:bg-indigo-700">
            <Database size={16} /> Scrape Now
          </button>
          <button onClick={async () => { try { await projectsAPI.send(id); loadData() } catch(e) { console.error(e) } }}
            className="flex items-center gap-2 bg-green-600 text-white px-4 py-2 rounded-lg text-sm hover:bg-green-700">
            <Send size={16} /> Send Batch
          </button>
        </div>
      )}

      {/* Quick Links */}
      <div className="flex gap-3 mb-6">
        <Link to={`/project/${id}/leads`} className="flex items-center gap-2 bg-white border px-4 py-2 rounded-lg text-sm hover:bg-gray-50">
          <Search size={16} className="text-blue-600" /> Browse Leads
        </Link>
        <Link to={`/project/${id}/replies`} className="flex items-center gap-2 bg-white border px-4 py-2 rounded-lg text-sm hover:bg-gray-50">
          <MessageSquare size={16} className="text-green-600" /> Reply Manager
        </Link>
        <Link to={`/project/${id}/errors`} className="flex items-center gap-2 bg-white border px-4 py-2 rounded-lg text-sm hover:bg-gray-50">
          <AlertTriangle size={16} className="text-yellow-600" /> Error Log
        </Link>
      </div>

      {/* Tabs */}
      <div className="flex gap-4 mb-6 border-b overflow-x-auto">
        {[
          { key: 'overview', icon: BarChart3, label: 'Overview' },
          { key: 'attribution', icon: TrendingUp, label: 'Source Attribution' },
          { key: 'leads', icon: Users, label: `Leads (${metrics?.leads_scraped || 0})` },
          { key: 'replies', icon: MessageSquare, label: `Replies (${replies.length})` },
          { key: 'config', icon: Settings, label: 'Sources & Templates' },
        ].map(tab => (
          <button key={tab.key} onClick={() => setActiveTab(tab.key)}
            className={`pb-4 px-4 flex items-center gap-2 whitespace-nowrap ${activeTab === tab.key ? 'border-b-2 border-blue-600 text-blue-600' : 'text-gray-500'}`}>
            <tab.icon size={20} /> {tab.label}
          </button>
        ))}
      </div>

      {/* Overview Tab */}
      {activeTab === 'overview' && metrics && (
        <div>
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-8">
            {[
              { label: 'Leads Scraped', value: metrics.leads_scraped || 0 },
              { label: 'Emails Sent', value: metrics.emails_sent || 0 },
              { label: 'Open Rate', value: `${metrics.open_rate?.toFixed(1) || 0}%` },
              { label: 'Click Rate', value: `${metrics.click_rate?.toFixed(1) || 0}%` },
              { label: 'Replies', value: metrics.replies || 0 },
              { label: 'Conversions', value: metrics.conversions || 0 },
              { label: 'Bounce Rate', value: `${metrics.bounce_rate?.toFixed(1) || 0}%`, danger: metrics.bounce_rate > 5 },
              { label: 'Revenue Est.', value: `$${metrics.revenue_est || 0}` },
            ].map((stat, i) => (
              <div key={i} className="bg-white p-4 rounded-lg shadow">
                <h3 className="text-gray-500 text-sm">{stat.label}</h3>
                <p className={`text-2xl font-bold ${stat.danger ? 'text-red-600' : ''}`}>{stat.value}</p>
              </div>
            ))}
          </div>
          {timelineMetrics.length > 0 && (
            <div className="bg-white p-6 rounded-lg shadow mb-8">
              <h3 className="text-lg font-semibold mb-4">Email Activity Timeline</h3>
              <ResponsiveContainer width="100%" height={300}>
                <BarChart data={timelineMetrics}>
                  <CartesianGrid strokeDasharray="3 3" />
                  <XAxis dataKey="date" />
                  <YAxis />
                  <Tooltip />
                  <Bar dataKey="emails_sent" fill="#3b82f6" name="Sent" />
                  <Bar dataKey="opens" fill="#10b981" name="Opens" />
                  <Bar dataKey="clicks" fill="#f59e0b" name="Clicks" />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>
      )}

      {/* Sources Tab */}
      {activeTab === 'attribution' && sourceMetrics.length > 0 && (
        <div className="bg-white rounded-lg shadow">
          <div className="p-6 border-b">
            <h3 className="text-lg font-semibold">Source Attribution</h3>
            <p className="text-gray-500 text-sm mt-1">Which sources drive clicks and conversions</p>
          </div>
          <div className="p-6">
            <table className="w-full">
              <thead>
                <tr className="border-b">
                  <th className="text-left py-3">Source</th>
                  <th className="text-right py-3">Leads</th>
                  <th className="text-right py-3">Clicks</th>
                  <th className="text-right py-3">%</th>
                  <th className="text-right py-3">Open Rate</th>
                  <th className="text-right py-3">Conv. Rate</th>
                </tr>
              </thead>
              <tbody>
                {sourceMetrics.map((s, i) => (
                  <tr key={i} className="border-b hover:bg-gray-50">
                    <td className="py-3 font-medium">{s.source_type}</td>
                    <td className="text-right py-3">{s.total_leads}</td>
                    <td className="text-right py-3">{s.clicks}</td>
                    <td className="text-right py-3">{s.click_percentage?.toFixed(1)}%</td>
                    <td className="text-right py-3">{s.open_rate?.toFixed(1)}%</td>
                    <td className="text-right py-3">{s.conversion_rate?.toFixed(1)}%</td>
                  </tr>
                ))}
              </tbody>
            </table>
            <div className="mt-8">
              <ResponsiveContainer width="100%" height={300}>
                <PieChart>
                  <Pie data={sourceMetrics} cx="50%" cy="50%" labelLine={false}
                    label={({ source_type, click_percentage }) => `${source_type}: ${click_percentage?.toFixed(1)}%`}
                    outerRadius={80} dataKey="clicks">
                    {sourceMetrics.map((_, i) => (<Cell key={i} fill={COLORS[i % COLORS.length]} />))}
                  </Pie>
                  <Tooltip />
                </PieChart>
              </ResponsiveContainer>
            </div>
          </div>
        </div>
      )}

      {/* Leads Tab */}
      {activeTab === 'leads' && (
        <div className="bg-white rounded-lg shadow">
          <div className="p-6 border-b flex items-center justify-between">
            <h3 className="text-lg font-semibold">Leads</h3>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full">
              <thead>
                <tr className="border-b bg-gray-50">
                  <th className="text-left py-3 px-4">Name</th>
                  <th className="text-left py-3 px-4">Email</th>
                  <th className="text-left py-3 px-4">Source</th>
                  <th className="text-center py-3 px-4">Status</th>
                  <th className="text-center py-3 px-4">Validated</th>
                  <th className="text-right py-3 px-4">Emails Sent</th>
                </tr>
              </thead>
              <tbody>
                {leads.map(lead => (
                  <tr key={lead.id} className="border-b hover:bg-gray-50">
                    <td className="py-3 px-4 font-medium">{lead.name}</td>
                    <td className="py-3 px-4 text-gray-600">{lead.email}</td>
                    <td className="py-3 px-4 text-gray-500 text-sm">{lead.source_type}</td>
                    <td className="text-center py-3 px-4">
                      <span className={`px-2 py-0.5 rounded text-xs ${lead.status === 'new' ? 'bg-blue-100 text-blue-700' : lead.status === 'contacted' ? 'bg-yellow-100 text-yellow-700' : lead.status === 'replied' ? 'bg-green-100 text-green-700' : 'bg-gray-100 text-gray-700'}`}>
                        {lead.status}
                      </span>
                    </td>
                    <td className="text-center py-3 px-4">
                      {lead.validated ? <span className="text-green-600 text-xs">Valid</span> : <span className="text-red-500 text-xs">Unverified</span>}
                    </td>
                    <td className="text-right py-3 px-4">{lead.next_email_number - 1 || 0}</td>
                  </tr>
                ))}
                {leads.length === 0 && (
                  <tr><td colSpan={6} className="p-8 text-center text-gray-500">Leads will appear here once the scraping runs.</td></tr>
                )}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Replies Tab */}
      {activeTab === 'replies' && (
        <div className="bg-white rounded-lg shadow">
          <div className="p-6 border-b">
            <h3 className="text-lg font-semibold">Replies ({replies.length})</h3>
          </div>
          <div className="divide-y">
            {replies.map(reply => (
              <div key={reply.id} className="p-6">
                <div className="flex items-start justify-between">
                  <div className="flex-1">
                    <p className="text-gray-700">{reply.reply_content}</p>
                    <p className="text-gray-500 text-sm mt-2">{new Date(reply.received_at).toLocaleString()}</p>
                    {reply.admin_response && (
                      <div className="mt-4 p-4 bg-blue-50 rounded">
                        <p className="text-sm text-gray-600"><strong>Response:</strong></p>
                        <p className="text-gray-700 mt-1">{reply.admin_response}</p>
                      </div>
                    )}
                  </div>
                  {reply.tag && (
                    <span className={`ml-4 px-3 py-1 rounded-full text-sm ${reply.tag === 'interested' ? 'bg-green-100 text-green-800' : reply.tag === 'not_interested' ? 'bg-red-100 text-red-800' : reply.tag === 'question' ? 'bg-yellow-100 text-yellow-800' : 'bg-gray-100 text-gray-800'}`}>
                      {reply.tag}
                    </span>
                  )}
                </div>
              </div>
            ))}
            {replies.length === 0 && <div className="p-12 text-center text-gray-500">No replies yet.</div>}
          </div>
        </div>
      )}

      {/* Sources & Templates Tab */}
      {activeTab === 'config' && (
        <div className="space-y-6">
          {/* Sources Configuration */}
          <div className="bg-white rounded-lg shadow">
            <div className="p-6 border-b">
              <h3 className="text-lg font-semibold">Lead Sources</h3>
              <p className="text-gray-500 text-sm mt-1">
                Configure which websites to scrape for leads. Source types: crypto_jobs, crypto_website, reddit, linkedin, etc.
              </p>
            </div>
            <div className="p-6">
              <table className="w-full">
                <thead>
                  <tr className="border-b">
                    <th className="text-left py-3">Source Type</th>
                    <th className="text-left py-3">URLs</th>
                    <th className="text-left py-3">Prompt Override</th>
                  </tr>
                </thead>
                <tbody>
                  {(project.sources_config || []).map((source, i) => (
                    <tr key={i} className="border-b hover:bg-gray-50">
                      <td className="py-3 font-mono text-sm">{source.source_type}</td>
                      <td className="py-3 text-sm">
                        {source.urls?.map((u, j) => <div key={j} className="text-blue-600 truncate max-w-[300px]">{u}</div>)}
                        {(!source.urls || source.urls.length === 0) && <span className="text-gray-400">No URLs configured</span>}
                      </td>
                      <td className="py-3 text-sm text-gray-500">{source.prompt || <span className="text-gray-400">Uses campaign prompt</span>}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
              {(project.sources_config || []).length === 0 && (
                <p className="text-gray-400 text-sm py-4">No sources configured. Edit the project to add sources.</p>
              )}
            </div>
          </div>

          {/* Email Templates */}
          <div className="bg-white rounded-lg shadow">
            <div className="p-6 border-b">
              <h3 className="text-lg font-semibold">Email Templates</h3>
              <p className="text-gray-500 text-sm mt-1">
                6-email sequence templates. Edit these in the project settings to customize your outreach copy.
                Variables: {'{name}'}, {'{context}'}, {'{from_name}'}, {'{booking_line}'}
              </p>
            </div>
            <div className="divide-y">
              {(project.email_templates || []).map((tmpl, i) => (
                <div key={i} className="p-4 hover:bg-gray-50">
                  <div className="flex items-center justify-between">
                    <span className="text-sm font-medium text-gray-700">Email #{tmpl.email_number}</span>
                    <span className="text-sm text-blue-600">{tmpl.subject}</span>
                  </div>
                  <p className="text-sm text-gray-500 mt-1 line-clamp-2">{tmpl.body?.substring(0, 150)}...</p>
                </div>
              ))}
              {(project.email_templates || []).length === 0 && (
                <div className="p-6 text-center text-gray-400 text-sm">
                  No custom templates configured. Default templates will be used. Edit the project to add custom templates.
                </div>
              )}
            </div>
          </div>
        </div>
      )}

      {/* Edit Modal */}
      {showEdit && (
        <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50 p-4">
          <div className="bg-white rounded-lg shadow-xl p-8 w-full max-w-lg max-h-[90vh] overflow-y-auto">
            <h2 className="text-xl font-semibold mb-6">Edit Project</h2>
            <form onSubmit={handleEdit}>
              <div className="space-y-4">
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">Project Name</label>
                  <input type="text" required value={editForm.name}
                    onChange={(e) => setEditForm({ ...editForm, name: e.target.value })}
                    className="w-full border rounded-lg px-3 py-2" />
                </div>
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">Campaign Prompt</label>
                  <textarea rows={3} required value={editForm.campaign_prompt}
                    onChange={(e) => setEditForm({ ...editForm, campaign_prompt: e.target.value })}
                    className="w-full border rounded-lg px-3 py-2" />
                </div>
                <div className="grid grid-cols-2 gap-4">
                  <div>
                    <label className="block text-sm font-medium text-gray-700 mb-1">Emails/Day</label>
                    <input type="number" min={200} max={390} value={editForm.daily_email_volume}
                      onChange={(e) => setEditForm({ ...editForm, daily_email_volume: parseInt(e.target.value) })}
                      className="w-full border rounded-lg px-3 py-2" />
                  </div>
                  <div>
                    <label className="block text-sm font-medium text-gray-700 mb-1">Window Start</label>
                    <input type="time" value={editForm.sending_window_start}
                      onChange={(e) => setEditForm({ ...editForm, sending_window_start: e.target.value })}
                      className="w-full border rounded-lg px-3 py-2" />
                  </div>
                </div>
                <div className="grid grid-cols-2 gap-4">
                  <div>
                    <label className="block text-sm font-medium text-gray-700 mb-1">Window End</label>
                    <input type="time" value={editForm.sending_window_end}
                      onChange={(e) => setEditForm({ ...editForm, sending_window_end: e.target.value })}
                      className="w-full border rounded-lg px-3 py-2" />
                  </div>
                </div>
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">
                    Physical Mailing Address <span className="text-gray-400">(required — CAN-SPAM)</span>
                  </label>
                  <input type="text" value={editForm.physical_address}
                    onChange={(e) => setEditForm({ ...editForm, physical_address: e.target.value })}
                    className="w-full border rounded-lg px-3 py-2"
                    placeholder="123 Main St, Suite 100, City, ST 12345" />
                  <p className="text-xs text-gray-400 mt-1">Sending is blocked until this is set.</p>
                </div>
                <div className="flex items-center gap-3">
                  <input type="checkbox" id="edit-calcom" checked={editForm.enable_calcom}
                    onChange={(e) => setEditForm({ ...editForm, enable_calcom: e.target.checked })} className="w-4 h-4" />
                  <label htmlFor="edit-calcom" className="text-sm font-medium text-gray-700">Enable Cal.com</label>
                </div>
                <div className="flex items-center gap-3">
                  <input type="checkbox" id="edit-whatsapp" checked={editForm.enable_whatsapp}
                    onChange={(e) => setEditForm({ ...editForm, enable_whatsapp: e.target.checked })} className="w-4 h-4" />
                  <label htmlFor="edit-whatsapp" className="text-sm font-medium text-gray-700">Enable WhatsApp</label>
                </div>
                <div>
                  <div className="flex items-center gap-3">
                    <input type="checkbox" id="edit-provide-urls" checked={editForm.provide_urls || false}
                      onChange={(e) => setEditForm({ ...editForm, provide_urls: e.target.checked })} className="w-4 h-4" />
                    <label htmlFor="edit-provide-urls" className="text-sm font-medium text-gray-700">
                      Provide specific URLs to scrape
                    </label>
                  </div>
                  <p className="text-xs text-gray-400 mt-1 ml-7">
                    Unchecked = the engine discovers US sources from the campaign prompt.
                  </p>
                  {editForm.provide_urls && (
                    <textarea rows={4} value={editForm.manual_urls || ''}
                      onChange={(e) => setEditForm({ ...editForm, manual_urls: e.target.value })}
                      className="w-full border rounded-lg px-3 py-2 mt-2 font-mono text-xs"
                      placeholder={"One URL per line"} />
                  )}
                </div>
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">Email Templates (JSON)</label>
                  <textarea rows={6} value={JSON.stringify(editForm.email_templates || [], null, 2)}
                    onChange={(e) => { try { setEditForm({ ...editForm, email_templates: JSON.parse(e.target.value) }) } catch {} }}
                    className="w-full border rounded-lg px-3 py-2 font-mono text-xs" />
                </div>
              </div>
              <div className="flex justify-end gap-3 mt-6">
                <button type="button" onClick={() => setShowEdit(false)} className="px-4 py-2 text-gray-600">Cancel</button>
                <button type="submit" className="px-4 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700">Save</button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  )
}
