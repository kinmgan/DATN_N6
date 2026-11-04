import { BrowserRouter, Navigate, Route, Routes } from 'react-router'
import { GuestRoute, ProtectedRoute } from '@/components/auth/ProtectedRoute'
import { UserWorkspaceLayout } from '@/components/layout/UserWorkspaceLayout'
import LoginPage from '@/pages/login'
import WorkspacesIndexPage from '@/pages/workspaces'
import WorkspaceDetailPage from '@/pages/workspaces/[workspaceId]'

/**
 * Bản đồ đường dẫn (URL) ánh xạ 1-1 với cấu trúc thư mục trong `src/pages/`
 */
export function AppRouter() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<Navigate to="/workspaces" replace />} />
        <Route element={<GuestRoute />}>
          <Route path="/login" element={<LoginPage />} />
        </Route>
        <Route element={<ProtectedRoute />}>
          <Route element={<UserWorkspaceLayout />}>
            <Route path="/workspaces" element={<WorkspacesIndexPage />} />
            <Route path="/workspaces/:workspaceId" element={<WorkspaceDetailPage />} />
          </Route>
        </Route>
      </Routes>
    </BrowserRouter>
  )
}

