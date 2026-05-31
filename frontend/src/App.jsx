import { Routes, Route, Navigate } from 'react-router-dom'
import { AuthProvider } from './contexts/AuthContext'
import PrivateRoute from './components/PrivateRoute'
import Layout from './components/Layout'
import Login from './pages/Login'
import Dashboard from './pages/Dashboard'
import RunList from './pages/RunList'
import RunDetail from './pages/RunDetail'
import NewRun from './pages/NewRun'
import Upload from './pages/Upload'
import Constraints from './pages/Constraints'

function AppShell({ children }) {
  return (
    <PrivateRoute>
      <Layout>{children}</Layout>
    </PrivateRoute>
  )
}

export default function App() {
  return (
    <AuthProvider>
      <Routes>
        <Route path="/login" element={<Login />} />
        <Route path="/dashboard" element={<AppShell><Dashboard /></AppShell>} />
        <Route path="/runs" element={<AppShell><RunList /></AppShell>} />
        <Route path="/runs/new" element={<AppShell><NewRun /></AppShell>} />
        <Route path="/runs/:id" element={<AppShell><RunDetail /></AppShell>} />
        <Route path="/upload" element={<AppShell><Upload /></AppShell>} />
        <Route path="/constraints" element={<AppShell><Constraints /></AppShell>} />
        <Route path="/" element={<Navigate to="/dashboard" replace />} />
        <Route path="*" element={<Navigate to="/dashboard" replace />} />
      </Routes>
    </AuthProvider>
  )
}
