import React, { useState, useEffect } from 'react'
import { useParams, useNavigate } from 'react-router-dom'
import { projectsAPI, leadsAPI } from '../services/api'
import { ArrowLeft, Search, Trash2, RefreshCw, Mail, Filter } from 'lucide-react'

export default function LeadExplorer() {
  const { id } = useParams()
  const navigate = useNavigate()
  const [project, setProject] = useState(null)
  const [leads, setLeads] = useState([])
  const [search, setSearch] = useState('')
  const [statusFilter, setStatusFilter] = useState('all')
  const [loading, setLoading] = useState(true)

  useEffect(() => { loadData() }, [id])

  const loadData = async () => {
    try {
      const [proj, leadsRes] = await Promise.all([
        projectsAPI.get(id),
        leadsAPI.list(id).catch(() => ({ data: [] })),
      ])
      setProject(proj.data)
      setLeads(leadsRes.data || [])
    } catch (err) {
      console.error(err)
    } finally {
      setLoading(false)
    }
  }

  const handleDelete = async (leadId) => {
    if (window.confirm('Delete this lead?')) {
      await leadsAPI.delete(leadId)
      loadData()
    }
  }

  const filtered = leads.filter(l => {
    if (statusFilter !== 'all' && l.status !== statusFilter) return false
    if (search) {
      const q = search.toLowerCase()
      return l.name?.toLowerCase().includes(q) || l.email?.toLowerCase().includes(q) || l.source_type?.toLowerCase().includes(q)
    }
    return true
  })

  if (loading) return <div className="flex items-center justify-center h-screen">Loading...</div>

  return (
    <div className="container mx-auto px-4 py-8">
      <button onClick={() => navigate(`/project/${id}`)} className="flex items-center gap-2 text-gray-600 hover:text-blue-600 mb-6">
        <ArrowLeft size={20} /> Back to Project
      </button>

      <div className="flex items-center justify-between mb-6">
        <h1 className="text-2xl font-bold">Leads {project?.name ? `- ${project.name}` : ''}</h1>
        <span className="text-gray-500">{leads.length} total</span>
      </div>

      {/* Search + Filter */}
      <div className="flex gap-4 mb-6">
        <div className="relative flex-1">
          <Search size={18} className="absolute left-3 top-1/2 -translate-y-1/2 text-gray-400" />
          <input type="text" placeholder="Search by name, email, source..." value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="w-full pl-10 pr-4 py-2 border rounded-lg" />
        </div>
        <div className="flex items-center gap-2">
          <Filter size={18} className="text-gray-400" />
          <select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}
            className="border rounded-lg px-3 py-2 text-sm">
            <option value="all">All Status</option>
            <option value="new">New</option>
            <option value="contacted">Contacted</option>
            <option value="replied">Replied</option>
            <option value="converted">Converted</option>
            <option value="bounced">Bounced</option>
            <option value="unsubscribed">Unsubscribed</option>
          </select>
        </div>
      </div>

      {/* Leads Table */}
      <div className="bg-white rounded-lg shadow overflow-x-auto">
        <table className="w-full">
          <thead>
            <tr className="border-b bg-gray-50 text-left text-sm">
              <th className="py-3 px-4">Name</th>
              <th className="py-3 px-4">Email</th>
              <th className="py-3 px-4">Source</th>
              <th className="py-3 px-4 text-center">Status</th>
              <th className="py-3 px-4 text-center">Score</th>
              <th className="py-3 px-4 text-center">Validated</th>
              <th className="py-3 px-4 text-center">Emails Sent</th>
              <th className="py-3 px-4 text-right">Actions</th>
            </tr>
          </thead>
          <tbody>
            {filtered.map(lead => (
              <tr key={lead.id} className="border-b hover:bg-gray-50">
                <td className="py-3 px-4 font-medium">{lead.name}</td>
                <td className="py-3 px-4 text-gray-600 text-sm">{lead.email}</td>
                <td className="py-3 px-4 text-gray-500 text-sm">{lead.source_type}</td>
                <td className="text-center py-3 px-4">
                  <span className={`px-2 py-0.5 rounded text-xs ${
                    lead.status === 'new' ? 'bg-blue-100 text-blue-700' :
                    lead.status === 'contacted' ? 'bg-yellow-100 text-yellow-700' :
                    lead.status === 'replied' ? 'bg-green-100 text-green-700' :
                    lead.status === 'converted' ? 'bg-purple-100 text-purple-700' :
                    lead.status === 'bounced' ? 'bg-red-100 text-red-700' :
                    'bg-gray-100 text-gray-700'
                  }`}>{lead.status}</span>
                </td>
                <td className="text-center py-3 px-4">
                  <span className={`text-xs font-medium ${
                    lead.score === 'high' ? 'text-green-600' :
                    lead.score === 'medium' ? 'text-yellow-600' : 'text-gray-500'
                  }`}>{lead.score}</span>
                </td>
                <td className="text-center py-3 px-4">
                  {lead.validated ? <span className="text-green-600 text-xs">Yes</span> : <span className="text-red-500 text-xs">No</span>}
                </td>
                <td className="text-center py-3 px-4">{lead.next_email_number - 1 || 0}</td>
                <td className="text-right py-3 px-4">
                  <button onClick={() => handleDelete(lead.id)} className="p-1 text-gray-400 hover:text-red-600" title="Delete">
                    <Trash2 size={16} />
                  </button>
                </td>
              </tr>
            ))}
            {filtered.length === 0 && (
              <tr><td colSpan={8} className="p-12 text-center text-gray-500">No leads found.</td></tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  )
}
