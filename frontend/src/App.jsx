import React from 'react'
import { BrowserRouter as Router, Routes, Route, Navigate } from 'react-router-dom'
import Dashboard from './pages/Dashboard'
import ProjectDetails from './pages/ProjectDetails'
import VideoProjects from './pages/VideoProjects'
import VideoProjectDetails from './pages/VideoProjectDetails'
import LeadExplorer from './pages/LeadExplorer'
import ReplyManager from './pages/ReplyManager'
import ErrorLogViewer from './pages/ErrorLogViewer'
import Grants from './pages/Grants'
import Login from './pages/Login'

function RequireAuth({ children }) {
  const token = localStorage.getItem('token')
  if (!token) return <Navigate to="/login" replace />
  return children
}

function App() {
  return (
    <Router>
      <div className="min-h-screen bg-gray-50">
        <Routes>
          <Route path="/login" element={<Login />} />
          <Route path="/" element={<RequireAuth><Dashboard /></RequireAuth>} />
          <Route path="/project/:id" element={<RequireAuth><ProjectDetails /></RequireAuth>} />
          <Route path="/project/:id/leads" element={<RequireAuth><LeadExplorer /></RequireAuth>} />
          <Route path="/project/:id/replies" element={<RequireAuth><ReplyManager /></RequireAuth>} />
          <Route path="/project/:id/errors" element={<RequireAuth><ErrorLogViewer /></RequireAuth>} />
          <Route path="/videos" element={<RequireAuth><VideoProjects /></RequireAuth>} />
          <Route path="/videos/:id" element={<RequireAuth><VideoProjectDetails /></RequireAuth>} />
          <Route path="/grants" element={<RequireAuth><Grants /></RequireAuth>} />
        </Routes>
      </div>
    </Router>
  )
}

export default App
