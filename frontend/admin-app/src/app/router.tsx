import { BrowserRouter, Navigate, Route, Routes } from 'react-router'
import { GuestRoute, ProtectedRoute } from '@/components/auth/ProtectedRoute'
import ApplicationsManagementPage from '@/pages/applications'
import AuditLogsPage from '@/pages/audit'
import AdminDashboardPage from '@/pages/dashboard'
import KnowledgeOpsPage from '@/pages/knowledge'
import AdminLoginPage from '@/pages/login'
import UsersManagementPage from '@/pages/users'

/**
 * Bản đồ đường dẫn (URL) ánh xạ 1-1 với cấu trúc thư mục trong `src/pages/`
 */
export function AppRouter() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<Navigate to="/dashboard" replace />} />
        <Route element={<GuestRoute />}>
          <Route path="/login" element={<AdminLoginPage />} />
        </Route>
        <Route element={<ProtectedRoute />}>
          <Route path="/dashboard" element={<AdminDashboardPage />} />
          <Route path="/applications" element={<ApplicationsManagementPage />} />
          <Route path="/users" element={<UsersManagementPage />} />
          <Route path="/knowledge" element={<KnowledgeOpsPage />} />
          <Route path="/audit" element={<AuditLogsPage />} />
        </Route>
      </Routes>
    </BrowserRouter>
  )
}
