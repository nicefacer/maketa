import React from 'react'
import { BrowserRouter as Router, Routes, Route } from 'react-router-dom'
import Dashboard from './pages/Dashboard'
import ProjectDetails from './pages/ProjectDetails'
import VideoProjects from './pages/VideoProjects'
import VideoProjectDetails from './pages/VideoProjectDetails'
import LeadExplorer from './pages/LeadExplorer'
import ReplyManager from './pages/ReplyManager'
import ErrorLogViewer from './pages/ErrorLogViewer'

function App() {
  return (
    <Router>
      <div className="min-h-screen bg-gray-50">
        <Routes>
          <Route path="/" element={<Dashboard />} />
          <Route path="/project/:id" element={<ProjectDetails />} />
          <Route path="/project/:id/leads" element={<LeadExplorer />} />
          <Route path="/project/:id/replies" element={<ReplyManager />} />
          <Route path="/project/:id/errors" element={<ErrorLogViewer />} />
          <Route path="/videos" element={<VideoProjects />} />
          <Route path="/videos/:id" element={<VideoProjectDetails />} />
        </Routes>
      </div>
    </Router>
  )
}

export default App
