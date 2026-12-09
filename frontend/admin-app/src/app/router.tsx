import { BrowserRouter, Navigate, Route, Routes } from 'react-router'
import { GuestRoute, ProtectedRoute } from '@/components/auth/ProtectedRoute'
import { AdminLayout } from '@/components/layout/AdminLayout'
import ApplicationsManagementPage from '@/pages/applications'
import AppraisalTemplateDetailPage from '@/pages/appraisal-templates/detail'
import AppraisalTemplatesPage from '@/pages/appraisal-templates'
import AuditLogsPage from '@/pages/audit'
import AdminDashboardPage from '@/pages/dashboard'
import KnowledgeOpsPage from '@/pages/knowledge'
import AdminLoginPage from '@/pages/login'
import PerformancePage from '@/pages/performance'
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
          <Route
            path="/dashboard"
            element={
              <AdminLayout>
                <AdminDashboardPage />
              </AdminLayout>
            }
          />
          <Route path="/applications" element={<ApplicationsManagementPage />} />
          <Route path="/applications/:applicationId" element={<ApplicationsManagementPage />} />
          <Route
            path="/users"
            element={
              <AdminLayout>
                <UsersManagementPage />
              </AdminLayout>
            }
          />
          <Route 
            path="/knowledge" 
            element={<AdminLayout>
              <KnowledgeOpsPage />
              </AdminLayout>
            } 
          />
          <Route
            path="/appraisal-templates"
            element={
              <AdminLayout>
                <AppraisalTemplatesPage />
              </AdminLayout>
            }
          />
          <Route
            path="/appraisal-templates/:templateId"
            element={
              <AdminLayout>
                <AppraisalTemplateDetailPage />
              </AdminLayout>
            }
          />
          <Route path="/performance" element={<PerformancePage />} />
          <Route path="/audit" element={<AuditLogsPage />} />
        </Route>
      </Routes>
    </BrowserRouter>
  )
}
