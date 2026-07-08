import React, { useState, useEffect } from 'react'
import { useParams, useNavigate } from 'react-router-dom'
import { projectsAPI, videosAPI, socialAPI } from '../services/api'
import {
  ArrowLeft, Video, Play, Loader, CheckCircle, AlertCircle, Clock, Send, X,
  Activity, FlaskConical
} from 'lucide-react'

const STATUS_ICONS = { draft: Clock, captioned: Loader, rendered: CheckCircle, posted: CheckCircle, failed: AlertCircle }
const STATUS_COLORS = { draft: 'text-gray-500', captioned: 'text-blue-500', rendered: 'text-green-500', posted: 'text-green-600', failed: 'text-red-500' }

export default function VideoProjectDetails() {
  const { id } = useParams()
  const navigate = useNavigate()
  const [project, setProject] = useState(null)
  const [videos, setVideos] = useState([])
  const [topics, setTopics] = useState([])
  const [loading, setLoading] = useState(true)
  const [generating, setGenerating] = useState(false)
  const [testing, setTesting] = useState(false)
  const [testResult, setTestResult] = useState(null)
  const [health, setHealth] = useState(null)
  const [sampling, setSampling] = useState(false)
  const [sampleResult, setSampleResult] = useState(null)

  useEffect(() => { loadData() }, [id])

  const loadData = async () => {
    try {
      const [projRes, vidRes, topicRes, healthRes] = await Promise.all([
        projectsAPI.get(id),
        videosAPI.list(id).catch(() => ({ data: [] })),
        videosAPI.getUnusedTopics(id).catch(() => ({ data: [] })),
        videosAPI.health().catch(() => ({ data: null })),
      ])
      setProject(projRes.data)
      setVideos(vidRes.data || [])
      setTopics(topicRes.data || [])
      setHealth(healthRes.data)
    } catch (error) {
      console.error('Error loading video project:', error)
    } finally {
      setLoading(false)
    }
  }

  const handleRenderSample = async () => {
    setSampling(true)
    setSampleResult(null)
    try {
      const res = await videosAPI.renderSample(id, false)
      setSampleResult({ ok: res.data.success, data: res.data })
    } catch (error) {
      setSampleResult({ ok: false, error: error.response?.data?.detail || 'Sample render failed', data: error.response?.data })
    } finally {
      setSampling(false)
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

  const handleTestPost = async (videoId) => {
    setTesting(true)
    setTestResult(null)
    try {
      const res = await socialAPI.testPost(id, videoId)
      setTestResult({ ok: res.data.posted, data: res.data })
      loadData()
    } catch (error) {
      setTestResult({
        ok: false,
        error: error.response?.data?.detail || 'Test post failed',
        data: error.response?.data,
      })
    } finally {
      setTesting(false)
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
        <div className="flex items-center gap-3">
          <button onClick={handleRenderSample} disabled={sampling}
            className="flex items-center gap-2 border border-gray-300 text-gray-700 px-4 py-3 rounded-lg hover:bg-gray-50 disabled:opacity-50 font-medium"
            title="Render one sample video end-to-end to prove the pipeline works">
            {sampling ? <Loader className="animate-spin" size={20} /> : <FlaskConical size={20} />}
            {sampling ? 'Rendering…' : 'Render Sample'}
          </button>
          <button onClick={() => handleTestPost()} disabled={testing}
            className="flex items-center gap-2 border border-purple-600 text-purple-700 px-4 py-3 rounded-lg hover:bg-purple-50 disabled:opacity-50 font-medium"
            title="Send the latest rendered video through Postiz to verify the integration">
            {testing ? <Loader className="animate-spin" size={20} /> : <Send size={20} />}
            {testing ? 'Testing…' : 'Test Postiz'}
          </button>
          <button onClick={handleGenerate} disabled={generating}
            className="flex items-center gap-2 bg-purple-600 text-white px-6 py-3 rounded-lg hover:bg-purple-700 disabled:opacity-50 text-lg font-medium">
            {generating ? <Loader className="animate-spin" size={20} /> : <Play size={20} />}
            {generating ? 'Starting...' : 'Run Pipeline'}
          </button>
        </div>
      </div>

      {/* Postiz test-post result */}
      {testResult && (
        <div className={`mb-6 rounded-lg border p-4 ${testResult.ok ? 'bg-green-50 border-green-200' : 'bg-red-50 border-red-200'}`}>
          <div className="flex items-start justify-between gap-4">
            <div className="flex items-start gap-2">
              {testResult.ok
                ? <CheckCircle size={18} className="text-green-600 mt-0.5" />
                : <AlertCircle size={18} className="text-red-600 mt-0.5" />}
              <div className="text-sm">
                <p className={`font-semibold ${testResult.ok ? 'text-green-800' : 'text-red-800'}`}>
                  {testResult.ok ? 'Postiz test post succeeded' : 'Postiz test post failed'}
                </p>
                {testResult.ok ? (
                  <p className="text-green-700 mt-1">
                    Post id: <code className="bg-white px-1 rounded">{testResult.data.postiz_post_id || 'n/a'}</code>
                    {testResult.data.hint && <span className="block text-green-600 mt-1">{testResult.data.hint}</span>}
                  </p>
                ) : (
                  <p className="text-red-700 mt-1">{testResult.error}</p>
                )}
                <pre className="mt-2 text-xs bg-white/70 rounded p-2 overflow-x-auto max-h-40">
                  {JSON.stringify(testResult.data?.results ?? testResult.data, null, 2)}
                </pre>
              </div>
            </div>
            <button onClick={() => setTestResult(null)} className="text-gray-400 hover:text-gray-600">
              <X size={16} />
            </button>
          </div>
        </div>
      )}

      {/* Stats */}
      <div className="grid grid-cols-1 md:grid-cols-4 gap-4 mb-6">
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
          <h3 className="text-gray-500 text-sm">Available Topics</h3>
          <p className="text-2xl font-bold">{topics.length}</p>
        </div>
      </div>

      {/* Sample render result */}
      {sampleResult && (
        <div className={`mb-6 rounded-lg border p-4 ${sampleResult.ok ? 'bg-green-50 border-green-200' : 'bg-red-50 border-red-200'}`}>
          <div className="flex items-start justify-between gap-4">
            <div className="flex items-start gap-2 text-sm">
              {sampleResult.ok ? <CheckCircle size={18} className="text-green-600 mt-0.5" /> : <AlertCircle size={18} className="text-red-600 mt-0.5" />}
              <div>
                <p className={`font-semibold ${sampleResult.ok ? 'text-green-800' : 'text-red-800'}`}>
                  {sampleResult.ok ? 'Sample video rendered successfully' : 'Sample render failed'}
                </p>
                {!sampleResult.ok && <p className="text-red-700 mt-1">{sampleResult.data?.error || sampleResult.error}</p>}
                <pre className="mt-2 text-xs bg-white/70 rounded p-2 overflow-x-auto max-h-48">
                  {JSON.stringify({ steps: sampleResult.data?.steps, validation: sampleResult.data?.validation, readiness: sampleResult.data?.readiness?.missing_required }, null, 2)}
                </pre>
              </div>
            </div>
            <button onClick={() => setSampleResult(null)} className="text-gray-400 hover:text-gray-600"><X size={16} /></button>
          </div>
        </div>
      )}

      {/* Engine Health panel */}
      {health && (
        <div className="bg-white border rounded-lg p-4 mb-6">
          <div className="flex items-center gap-2 mb-3">
            <Activity size={18} className="text-purple-600" />
            <h2 className="text-lg font-semibold">Engine Health</h2>
            <span className={`ml-2 text-xs px-2 py-0.5 rounded ${health.can_render ? 'bg-green-100 text-green-700' : 'bg-red-100 text-red-700'}`}>
              {health.can_render ? 'Can render' : 'Cannot render'}
            </span>
            <span className={`text-xs px-2 py-0.5 rounded ${health.can_post ? 'bg-green-100 text-green-700' : 'bg-gray-100 text-gray-600'}`}>
              {health.can_post ? 'Can post' : 'Posting off'}
            </span>
          </div>
          {health.missing_required?.length > 0 && (
            <p className="text-sm text-red-700 mb-3">Missing required: {health.missing_required.join(', ')}</p>
          )}
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-x-6 gap-y-1 text-sm">
            {Object.entries(health.checks || {}).map(([name, c]) => (
              <div key={name} className="flex items-start gap-2">
                <span className={`mt-1 w-2 h-2 rounded-full flex-shrink-0 ${c.ok ? 'bg-green-500' : (c.required ? 'bg-red-500' : 'bg-yellow-400')}`} />
                <span className="text-gray-700">
                  <span className="font-medium">{name}</span>
                  {c.required && !c.ok && <span className="text-red-600"> (required)</span>}
                  <span className="text-gray-400"> — {c.detail}</span>
                </span>
              </div>
            ))}
          </div>
        </div>
      )}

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
                          {video.duration_seconds ? <span>{video.duration_seconds}s</span> : null}
                          {video.created_at && <span>{new Date(video.created_at).toLocaleDateString()}</span>}
                        </div>
                        {video.status === 'failed' && video.failure_reason && (
                          <p className="mt-1 text-xs text-red-600">
                            Failed at <span className="font-medium">{video.failed_stage || 'unknown'}</span>: {video.failure_reason}
                          </p>
                        )}
                      </div>
                      <div className="flex items-center gap-2">
                        {(video.status === 'rendered' || video.status === 'posted') && video.video_path && (
                          <button onClick={() => handleTestPost(video.id)} disabled={testing}
                            className="text-xs border border-purple-600 text-purple-700 px-2 py-1 rounded hover:bg-purple-50 disabled:opacity-50 flex items-center gap-1"
                            title="Send this video through Postiz">
                            <Send size={12} /> Test Postiz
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
    </div>
  )
}
