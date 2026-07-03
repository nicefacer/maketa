import React, { useState, useEffect } from 'react'
import { useParams, useNavigate } from 'react-router-dom'
import { projectsAPI, errorLogsAPI } from '../services/api'
import { ArrowLeft, AlertTriangle, CheckCircle, XCircle, RefreshCw } from 'lucide-react'

export default function ErrorLogViewer() {
  const { id } = useParams()
  const navigate = useNavigate()
  const [project, setProject] = useState(null)
  const [errors, setErrors] = useState([])
  const [severityFilter, setSeverityFilter] = useState('')
  const [loading, setLoading] = useState(true)

  useEffect(() => { loadData() }, [id, severityFilter])

  const loadData = async () => {
    try {
      const [proj, errRes] = await Promise.all([
        projectsAPI.get(id),
        errorLogsAPI.list(id, severityFilter || null),
      ])
      setProject(proj.data)
      setErrors(errRes.data || [])
    } catch (err) {
      console.error(err)
    } finally {
      setLoading(false)
    }
  }

  const severityColor = (s) => ({
    critical: 'bg-red-100 text-red-700',
    high: 'bg-orange-100 text-orange-700',
    medium: 'bg-yellow-100 text-yellow-700',
    low: 'bg-blue-100 text-blue-700',
  }[s] || 'bg-gray-100 text-gray-700')

  if (loading) return <div className="flex items-center justify-center h-screen">Loading...</div>

  return (
    <div className="container mx-auto px-4 py-8">
      <button onClick={() => navigate(`/project/${id}`)} className="flex items-center gap-2 text-gray-600 hover:text-blue-600 mb-6">
        <ArrowLeft size={20} /> Back to Project
      </button>

      <div className="flex items-center justify-between mb-6">
        <div className="flex items-center gap-3">
          <AlertTriangle size={24} className="text-yellow-600" />
          <h1 className="text-2xl font-bold">Error Log {project?.name ? `- ${project.name}` : ''}</h1>
          <span className="text-gray-500 text-sm">{errors.length} entries</span>
        </div>
        <div className="flex items-center gap-2">
          <select value={severityFilter} onChange={(e) => setSeverityFilter(e.target.value)}
            className="border rounded-lg px-3 py-2 text-sm">
            <option value="">All Severities</option>
            <option value="critical">Critical</option>
            <option value="high">High</option>
            <option value="medium">Medium</option>
            <option value="low">Low</option>
          </select>
          <button onClick={loadData} className="p-2 text-gray-500 hover:text-blue-600">
            <RefreshCw size={20} />
          </button>
        </div>
      </div>

      <div className="bg-white rounded-lg shadow overflow-x-auto">
        <table className="w-full">
          <thead>
            <tr className="border-b bg-gray-50 text-left text-sm">
              <th className="py-3 px-4">Severity</th>
              <th className="py-3 px-4">Type</th>
              <th className="py-3 px-4">Message</th>
              <th className="py-3 px-4">Time</th>
              <th className="py-3 px-4 text-center">Resolved</th>
            </tr>
          </thead>
          <tbody>
            {errors.map(err => (
              <tr key={err.id} className="border-b hover:bg-gray-50">
                <td className="py-3 px-4">
                  <span className={`px-2 py-0.5 rounded text-xs font-medium ${severityColor(err.severity)}`}>
                    {err.severity}
                  </span>
                </td>
                <td className="py-3 px-4 text-sm font-mono text-gray-600">{err.error_type}</td>
                <td className="py-3 px-4 text-sm text-gray-700 max-w-md truncate">{err.error_message}</td>
                <td className="py-3 px-4 text-sm text-gray-500">
                  {new Date(err.occurred_at).toLocaleString()}
                </td>
                <td className="text-center py-3 px-4">
                  {err.resolved
                    ? <CheckCircle size={18} className="text-green-500 inline" />
                    : <XCircle size={18} className="text-red-400 inline" />
                  }
                </td>
              </tr>
            ))}
            {errors.length === 0 && (
              <tr><td colSpan={5} className="p-12 text-center text-gray-500">No errors found.</td></tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  )
}
