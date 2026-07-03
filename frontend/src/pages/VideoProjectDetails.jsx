import React, { useState, useEffect } from 'react'
import { useParams, useNavigate } from 'react-router-dom'
import { projectsAPI, videosAPI, socialAPI } from '../services/api'
import {
  ArrowLeft, Video, Play, Loader, CheckCircle, AlertCircle, Clock,
  Link2, Unlink, Plus, Trash2
} from 'lucide-react'

const STATUS_ICONS = { draft: Clock, captioned: Loader, rendered: CheckCircle, posted: CheckCircle, failed: AlertCircle }
const STATUS_COLORS = { draft: 'text-gray-500', captioned: 'text-blue-500', rendered: 'text-green-500', posted: 'text-green-600', failed: 'text-red-500' }
const PLATFORM_NAMES = { tiktok: 'TikTok', instagram: 'Instagram', youtube: 'YouTube', facebook: 'Facebook' }
const PLATFORM_COLORS = { tiktok: 'bg-black text-white', instagram: 'bg-pink-600 text-white', youtube: 'bg-red-600 text-white', facebook: 'bg-blue-600 text-white' }

export default function VideoProjectDetails() {
  const { id } = useParams()
  const navigate = useNavigate()
  const [project, setProject] = useState(null)
  const [videos, setVideos] = useState([])
  const [topics, setTopics] = useState([])
  const [socialAccounts, setSocialAccounts] = useState([])
  const [loading, setLoading] = useState(true)
  const [generating, setGenerating] = useState(false)
  const [showConnect, setShowConnect] = useState(false)
  const [connectForm, setConnectForm] = useState({ platform: 'tiktok', account_name: '', account_id: '', access_token: '' })

  useEffect(() => { loadData() }, [id])

  const loadData = async () => {
    try {
      const [projRes, vidRes, topicRes, socRes] = await Promise.all([
        projectsAPI.get(id),
        videosAPI.list(id).catch(() => ({ data: [] })),
        videosAPI.getUnusedTopics(id).catch(() => ({ data: [] })),
        socialAPI.getAccounts(id).catch(() => ({ data: [] })),
      ])
      setProject(projRes.data)
      setVideos(vidRes.data || [])
      setTopics(topicRes.data || [])
      setSocialAccounts(socRes.data || [])
    } catch (error) {
      console.error('Error loading video project:', error)
    } finally {
      setLoading(false)
    }
  }

  const handleGenerate = async () => {
    if (!window.confirm('Start video generation pipeline?')) return
    setGenerating(true)
    try {
      await videosAPI.generate(id)
      alert('Pipeline started.')
    } catch (error) {
      alert('Failed to start.')
    } finally {
      setGenerating(false)
    }
  }

  const handleConnect = async (e) => {
    e.preventDefault()
    try {
      await socialAPI.connect(id, { ...connectForm, project_id: id })
      setShowConnect(false)
      setConnectForm({ platform: 'tiktok', account_name: '', account_id: '', access_token: '' })
      const res = await socialAPI.getAccounts(id)
      setSocialAccounts(res.data)
    } catch (error) {
      alert('Failed to connect account.')
    }
  }

  const handleDisconnect = async (accountId) => {
    if (!window.confirm('Disconnect this social account?')) return
    try {
      await socialAPI.disconnect(id, accountId)
      const res = await socialAPI.getAccounts(id)
      setSocialAccounts(res.data)
    } catch (error) {
      alert('Failed to disconnect.')
    }
  }

  const handlePostVideo = async (videoId) => {
    try {
      await socialAPI.post(id, videoId)
      alert('Posting started.')
    } catch (error) {
      alert('Failed to post.')
    }
  }

  if (loading) return <div className="flex items-center justify-center h-screen">Loading...</div>
  if (!project) return <div className="flex items-center justify-center h-screen">Project not found</div>

  const postedCount = videos.filter(v => v.status === 'posted').length
  const renderedCount = videos.filter(v => v.status === 'rendered').length

  return (
    <div className="container mx-auto px-4 py-8">
      <div className="flex items-center justify-between mb-8">
        <div className="flex items-center gap-4">
          <button onClick={() => navigate('/videos')} className="flex items-center gap-2 text-gray-600 hover:text-blue-600">
            <ArrowLeft size={20} /> Back
          </button>
          <div>
            <h1 className="text-3xl font-bold flex items-center gap-3">
              <Video className="text-purple-600" size={28} /> {project.name}
            </h1>
            <p className="text-gray-500">{project.video_niche || 'No niche set'}</p>
          </div>
        </div>
        <button onClick={handleGenerate} disabled={generating}
          className="flex items-center gap-2 bg-purple-600 text-white px-6 py-3 rounded-lg hover:bg-purple-700 disabled:opacity-50 text-lg font-medium">
          {generating ? <Loader className="animate-spin" size={20} /> : <Play size={20} />}
          {generating ? 'Starting...' : 'Run Pipeline'}
        </button>
      </div>

      {/* Stats */}
      <div className="grid grid-cols-1 md:grid-cols-5 gap-4 mb-8">
        <div className="bg-white p-4 rounded-lg shadow">
          <h3 className="text-gray-500 text-sm">Total Videos</h3>
          <p className="text-2xl font-bold">{videos.length}</p>
        </div>
        <div className="bg-white p-4 rounded-lg shadow">
          <h3 className="text-gray-500 text-sm">Rendered</h3>
          <p className="text-2xl font-bold text-blue-600">{renderedCount}</p>
        </div>
        <div className="bg-white p-4 rounded-lg shadow">
          <h3 className="text-gray-500 text-sm">Posted</h3>
          <p className="text-2xl font-bold text-green-600">{postedCount}</p>
        </div>
        <div className="bg-white p-4 rounded-lg shadow">
          <h3 className="text-gray-500 text-sm">Connected Accounts</h3>
          <p className="text-2xl font-bold text-purple-600">{socialAccounts.length}</p>
        </div>
        <div className="bg-white p-4 rounded-lg shadow">
          <h3 className="text-gray-500 text-sm">Available Topics</h3>
          <p className="text-2xl font-bold">{topics.length}</p>
        </div>
      </div>

      {/* Social Accounts Section */}
      <div className="bg-white rounded-lg shadow mb-6">
        <div className="p-4 border-b flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Link2 size={18} className="text-purple-600" />
            <h2 className="text-lg font-semibold">Social Accounts</h2>
          </div>
          <button onClick={() => setShowConnect(true)}
            className="flex items-center gap-1 text-sm bg-purple-600 text-white px-3 py-1.5 rounded hover:bg-purple-700">
            <Plus size={16} /> Connect Account
          </button>
        </div>
        <div className="divide-y">
          {socialAccounts.map(acct => (
            <div key={acct.id} className="p-4 flex items-center justify-between hover:bg-gray-50">
              <div className="flex items-center gap-3">
                <span className={`px-2 py-0.5 rounded text-xs font-medium ${PLATFORM_COLORS[acct.platform] || 'bg-gray-100'}`}>
                  {PLATFORM_NAMES[acct.platform] || acct.platform}
                </span>
                <span className="font-medium">{acct.account_name || acct.account_id || acct.platform}</span>
                <span className="text-xs text-green-600 flex items-center gap-1">
                  <CheckCircle size={12} /> Connected
                </span>
              </div>
              <button onClick={() => handleDisconnect(acct.id)}
                className="p-1.5 text-gray-400 hover:text-red-600 rounded">
                <Trash2 size={16} />
              </button>
            </div>
          ))}
          {socialAccounts.length === 0 && (
            <div className="p-6 text-center text-gray-500 text-sm">
              No social accounts connected. Connect TikTok, Instagram, or YouTube so the pipeline can post videos.
            </div>
          )}
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Videos List */}
        <div className="lg:col-span-2">
          <div className="bg-white rounded-lg shadow">
            <div className="p-4 border-b">
              <h2 className="text-lg font-semibold">Produced Videos</h2>
            </div>
            <div className="divide-y">
              {videos.map(video => {
                const StatusIcon = STATUS_ICONS[video.status] || Clock
                const statusColor = STATUS_COLORS[video.status] || 'text-gray-500'
                return (
                  <div key={video.id} className="p-4 hover:bg-gray-50">
                    <div className="flex items-center justify-between">
                      <div>
                        <p className="font-medium">{video.title || `Video #${video.id}`}</p>
                        <div className="flex items-center gap-3 mt-1 text-sm text-gray-500">
                          <span className={`flex items-center gap-1 ${statusColor}`}>
                            <StatusIcon size={14} /> {video.status}
                          </span>
                          {video.duration_seconds && <span>{video.duration_seconds}s</span>}
                          {video.created_at && <span>{new Date(video.created_at).toLocaleDateString()}</span>}
                        </div>
                      </div>
                      <div className="flex items-center gap-2">
                        {video.status === 'rendered' && socialAccounts.length > 0 && (
                          <button onClick={() => handlePostVideo(video.id)}
                            className="text-xs bg-green-600 text-white px-2 py-1 rounded hover:bg-green-700">
                            Post Now
                          </button>
                        )}
                        {video.status === 'posted' && <span className="text-xs text-green-600">Posted</span>}
                      </div>
                    </div>
                  </div>
                )
              })}
              {videos.length === 0 && (
                <div className="p-8 text-center text-gray-500">No videos yet. Click "Run Pipeline" to start generating.</div>
              )}
            </div>
          </div>
        </div>

        {/* Topics Sidebar */}
        <div>
          <div className="bg-white rounded-lg shadow">
            <div className="p-4 border-b">
              <h2 className="text-lg font-semibold">Trending Topics</h2>
            </div>
            <div className="divide-y max-h-[600px] overflow-y-auto">
              {topics.map(topic => (
                <div key={topic.id} className="p-3 hover:bg-gray-50">
                  <p className="text-sm font-medium">{topic.topic_text}</p>
                  <div className="flex items-center gap-2 mt-1 text-xs text-gray-500">
                    <span>Score: {topic.score?.toFixed(1) || 0}</span>
                    <span>Source: {topic.source}</span>
                  </div>
                </div>
              ))}
              {topics.length === 0 && (
                <div className="p-4 text-sm text-gray-500 text-center">
                  No topics yet. Run the pipeline to discover trending topics.
                </div>
              )}
            </div>
          </div>
        </div>
      </div>

      {/* Connect Account Modal */}
      {showConnect && (
        <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50">
          <div className="bg-white rounded-lg shadow-xl p-8 w-full max-w-md mx-4">
            <h2 className="text-xl font-semibold mb-6">Connect Social Account</h2>
            <form onSubmit={handleConnect}>
              <div className="space-y-4">
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">Platform</label>
                  <select value={connectForm.platform}
                    onChange={(e) => setConnectForm({ ...connectForm, platform: e.target.value })}
                    className="w-full border rounded-lg px-3 py-2">
                    <option value="tiktok">TikTok</option>
                    <option value="instagram">Instagram</option>
                    <option value="youtube">YouTube</option>
                    <option value="facebook">Facebook</option>
                  </select>
                </div>
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">Account Label</label>
                  <input type="text" required value={connectForm.account_name}
                    onChange={(e) => setConnectForm({ ...connectForm, account_name: e.target.value })}
                    className="w-full border rounded-lg px-3 py-2" placeholder="e.g. My TikTok Account" />
                </div>
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">Username / Email</label>
                  <input type="text" required value={connectForm.account_id}
                    onChange={(e) => setConnectForm({ ...connectForm, account_id: e.target.value })}
                    className="w-full border rounded-lg px-3 py-2" placeholder="your@email.com or @username" />
                </div>
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">Password</label>
                  <input type="password" required value={connectForm.access_token}
                    onChange={(e) => setConnectForm({ ...connectForm, access_token: e.target.value })}
                    className="w-full border rounded-lg px-3 py-2" placeholder="Your platform password" />
                </div>
              </div>
              <div className="flex justify-end gap-3 mt-6">
                <button type="button" onClick={() => setShowConnect(false)}
                  className="px-4 py-2 text-gray-600 hover:text-gray-800">Cancel</button>
                <button type="submit"
                  className="px-4 py-2 bg-purple-600 text-white rounded-lg hover:bg-purple-700">Connect</button>
              </div>
            </form>
            <p className="mt-4 text-xs text-gray-400">
              Your credentials are stored encrypted per project. The system logs in and saves your session, so you only enter your password once per account.
            </p>
          </div>
        </div>
      )}
    </div>
  )
}
