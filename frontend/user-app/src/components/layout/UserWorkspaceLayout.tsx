import { PanelLeftOpen } from 'lucide-react'
import { useEffect } from 'react'
import { Outlet, useLocation } from 'react-router'
import { WorkspaceSidebar } from '@/components/workspace/WorkspaceSidebar'
import { useWorkspaceStore } from '@/stores/workspace.store'

export function UserWorkspaceLayout() {
  const { isSidebarOpen, toggleSidebar, fetchWorkspaces } = useWorkspaceStore()
  const location = useLocation()
  const isAppraisalRoute = /\/workspaces\/[^/]+\/appraisal(\/|$)/.test(location.pathname)

  useEffect(() => {
    void fetchWorkspaces().catch(() => {
      // Lỗi đã được lưu trong workspacesError của store để hiển thị tại Sidebar
    })
  }, [fetchWorkspaces])

  return (
    <div className="flex h-screen w-full overflow-hidden bg-surface-elevated text-body print:block print:h-auto print:overflow-visible">
      <WorkspaceSidebar />

      <main className="relative flex-1 h-full overflow-y-auto print:h-auto print:overflow-visible">
        {!isSidebarOpen && !isAppraisalRoute && (
          <div className="sticky top-3 left-3 z-20 inline-block pl-3 pt-1 print:hidden">
            <button
              type="button"
              onClick={toggleSidebar}
              title="Mở thanh bên"
              aria-label="Mở thanh bên"
              className="p-2 rounded-lg border border-line bg-surface-elevated text-muted hover:text-heading hover:bg-surface shadow-2xs transition-colors cursor-pointer"
            >
              <PanelLeftOpen className="w-4 h-4" />
            </button>
          </div>
        )}

        <Outlet />
      </main>
    </div>
  )
}

