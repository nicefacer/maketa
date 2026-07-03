import React, { useState, useEffect } from 'react'
import { useParams, useNavigate } from 'react-router-dom'
import { projectsAPI, repliesAPI, leadsAPI } from '../services/api'
import { ArrowLeft, MessageSquare, Send, Tag } from 'lucide-react'

export default function ReplyManager() {
  const { id } = useParams()
  const navigate = useNavigate()
  const [project, setProject] = useState(null)
  const [replies, setReplies] = useState([])
  const [leads, setLeads] = useState({})
  const [loading, setLoading] = useState(true)
  const [respondForm, setRespondForm] = useState({})

  useEffect(() => { loadData() }, [id])

  const loadData = async () => {
    try {
      const [proj, repliesRes, leadsRes] = await Promise.all([
        projectsAPI.get(id),
        repliesAPI.getProjectReplies(id),
        leadsAPI.list(id).catch(() => ({ data: [] })),
      ])
      setProject(proj.data)
      setReplies(repliesRes.data || [])
      const leadMap = {}
      ;(leadsRes.data || []).forEach(l => { leadMap[l.id] = l })
      setLeads(leadMap)
    } catch (err) {
      console.error(err)
    } finally {
      setLoading(false)
    }
  }

  const handleTag = async (replyId, tag) => {
    await repliesAPI.update(replyId, { tag })
    loadData()
  }

  const handleRespond = async (replyId) => {
    const response = respondForm[replyId]
    if (!response?.trim()) return
    await repliesAPI.update(replyId, { admin_response: response, admin_responded_by: 'admin' })
    setRespondForm({ ...respondForm, [replyId]: '' })
    loadData()
  }

  if (loading) return <div className="flex items-center justify-center h-screen">Loading...</div>

  return (
    <div className="container mx-auto px-4 py-8">
      <button onClick={() => navigate(`/project/${id}`)} className="flex items-center gap-2 text-gray-600 hover:text-blue-600 mb-6">
        <ArrowLeft size={20} /> Back to Project
      </button>

      <div className="flex items-center gap-3 mb-6">
        <MessageSquare size={24} className="text-blue-600" />
        <h1 className="text-2xl font-bold">Reply Manager {project?.name ? `- ${project.name}` : ''}</h1>
        <span className="bg-blue-100 text-blue-700 text-sm px-3 py-1 rounded-full">{replies.length} replies</span>
      </div>

      <div className="space-y-4">
        {replies.map(reply => {
          const lead = leads[reply.lead_id] || {}
          return (
            <div key={reply.id} className="bg-white rounded-lg shadow p-6">
              <div className="flex items-start justify-between mb-4">
                <div>
                  <p className="font-medium">{lead.name || 'Unknown Lead'}</p>
                  <p className="text-sm text-gray-500">{lead.email} &middot; {new Date(reply.received_at).toLocaleString()}</p>
                </div>
                <div className="flex items-center gap-2">
                  {['interested', 'not_interested', 'question', 'unsubscribe'].map(t => (
                    <button key={t} onClick={() => handleTag(reply.id, reply.tag === t ? null : t)}
                      className={`px-3 py-1 rounded text-xs font-medium ${
                        reply.tag === t
                          ? t === 'interested' ? 'bg-green-100 text-green-700 ring-2 ring-green-400'
                            : t === 'not_interested' ? 'bg-red-100 text-red-700 ring-2 ring-red-400'
                            : t === 'question' ? 'bg-yellow-100 text-yellow-700 ring-2 ring-yellow-400'
                            : 'bg-gray-100 text-gray-700 ring-2 ring-gray-400'
                          : 'bg-gray-50 text-gray-500 hover:bg-gray-100'
                      }`}>
                      {t.replace('_', ' ')}
                    </button>
                  ))}
                </div>
              </div>

              <div className="bg-gray-50 rounded-lg p-4 mb-4">
                <p className="text-gray-700 whitespace-pre-wrap">{reply.reply_content}</p>
              </div>

              {reply.admin_response && (
                <div className="bg-blue-50 rounded-lg p-4 mb-4 border border-blue-100">
                  <p className="text-xs text-blue-600 font-medium mb-1">Your Response:</p>
                  <p className="text-gray-700">{reply.admin_response}</p>
                </div>
              )}

              <div className="flex gap-3">
                <input type="text" placeholder="Type your response..." value={respondForm[reply.id] || ''}
                  onChange={(e) => setRespondForm({ ...respondForm, [reply.id]: e.target.value })}
                  className="flex-1 border rounded-lg px-4 py-2 text-sm" />
                <button onClick={() => handleRespond(reply.id)}
                  className="flex items-center gap-1 bg-blue-600 text-white px-4 py-2 rounded-lg text-sm hover:bg-blue-700">
                  <Send size={16} /> Send
                </button>
              </div>
            </div>
          )
        })}
        {replies.length === 0 && (
          <div className="bg-white rounded-lg shadow p-12 text-center text-gray-500">
            <MessageSquare size={48} className="mx-auto mb-4 text-gray-300" />
            <p className="text-lg">No replies yet</p>
            <p className="text-sm">Replies will appear here once leads start responding to your emails.</p>
          </div>
        )}
      </div>
    </div>
  )
}
