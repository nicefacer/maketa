import React, { useState, useEffect } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { projectsAPI, videosAPI } from '../services/api'
import { ArrowLeft, Video, Play, Square, Plus, BarChart3, Trash2 } from 'lucide-react'

export default function VideoProjects() {
  const navigate = useNavigate()
  const [projects, setProjects] = useState([])
  const [allVideos, setAllVideos] = useState([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    loadData()
  }, [])

  const loadData = async () => {
    try {
      const [projRes, vidRes] = await Promise.all([
        projectsAPI.getAll(),
        videosAPI.listAll().catch(() => ({ data: [] })),
      ])
      const videoProjects = projRes.data.filter(p =>
        p.project_type === 'video' || p.project_type === 'hybrid'
      )
      setProjects(videoProjects)
      setAllVideos(vidRes.data || [])
    } catch (error) {
      console.error('Error loading video projects:', error)
    } finally {
      setLoading(false)
    }
  }

  const getVideoCount = (projectId) =>
    allVideos.filter(v => v.project_id === projectId).length

  const getPostedCount = (projectId) =>
    allVideos.filter(v => v.project_id === projectId && v.status === 'posted').length

  if (loading) {
    return <div className="flex items-center justify-center h-screen">Loading...</div>
  }

  return (
    <div className="container mx-auto px-4 py-8">
      <div className="flex justify-between items-center mb-8">
        <div className="flex items-center gap-4">
          <button onClick={() => navigate('/')} className="flex items-center gap-2 text-gray-600 hover:text-blue-600">
            <ArrowLeft size={20} />
            Back
          </button>
          <h1 className="text-3xl font-bold">Video Projects</h1>
        </div>
        <button onClick={() => navigate('/')}
          className="flex items-center gap-2 bg-blue-600 text-white px-4 py-2 rounded-lg hover:bg-blue-700">
          <Plus size={20} />
          New Project
        </button>
      </div>

      {/* Stats */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mb-8">
        <div className="bg-white p-6 rounded-lg shadow">
          <h3 className="text-gray-500 text-sm">Video Projects</h3>
          <p className="text-2xl font-bold">{projects.length}</p>
        </div>
        <div className="bg-white p-6 rounded-lg shadow">
          <h3 className="text-gray-500 text-sm">Total Videos</h3>
          <p className="text-2xl font-bold">{allVideos.length}</p>
        </div>
        <div className="bg-white p-6 rounded-lg shadow">
          <h3 className="text-gray-500 text-sm">Posted</h3>
          <p className="text-2xl font-bold">{allVideos.filter(v => v.status === 'posted').length}</p>
        </div>
      </div>

      {/* Projects Grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
        {projects.map(project => (
          <div key={project.id} className="bg-white rounded-lg shadow hover:shadow-md transition-shadow">
            <div className="p-6">
              <div className="flex items-center justify-between mb-4">
                <div className="flex items-center gap-2">
                  <Video className="text-purple-600" size={24} />
                  <h3 className="text-lg font-semibold">{project.name}</h3>
                </div>
                <span className={`px-2 py-0.5 rounded text-xs font-medium ${
                  project.status === 'active' ? 'bg-green-100 text-green-800' :
                  project.status === 'paused' ? 'bg-yellow-100 text-yellow-800' :
                  'bg-gray-100 text-gray-800'
                }`}>
                  {project.status}
                </span>
              </div>

              <div className="space-y-2 text-sm text-gray-600 mb-4">
                <p><span className="font-medium">Niche:</span> {project.video_niche || 'Not set'}</p>
                <p><span className="font-medium">Platforms:</span> {project.target_platforms}</p>
                <p><span className="font-medium">Videos:</span> {getVideoCount(project.id)} total / {getPostedCount(project.id)} posted</p>
              </div>

              <div className="flex gap-2">
                <Link to={`/videos/${project.id}`}
                  className="flex-1 flex items-center justify-center gap-2 bg-purple-600 text-white px-3 py-2 rounded-lg text-sm hover:bg-purple-700">
                  <BarChart3 size={16} />
                  Manage
                </Link>
              </div>
            </div>
          </div>
        ))}
        {projects.length === 0 && (
          <div className="col-span-full p-12 text-center text-gray-500">
            No video projects yet. Create a project with type "Video" or "Hybrid" to get started.
          </div>
        )}
      </div>
    </div>
  )
}
