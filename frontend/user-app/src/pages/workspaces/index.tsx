import { useEffect, useState } from 'react'
import { BookmarkModal } from '@/components/workspace/BookmarkModal'
import { WorkspaceSidebar } from '@/components/workspace/WorkspaceSidebar'
import { ConversationView } from '@/components/conversation/ConversationView'
import type { WorkspaceListItem } from '@/services/workspaceService'
import { workspaceService } from '@/services/workspaceService'

export default function WorkspacesIndexPage() {
  const [workspaces, setWorkspaces] = useState<WorkspaceListItem[]>([])
  const [selectedWorkspace, setSelectedWorkspace] = useState<WorkspaceListItem | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [isBookmarkOpen, setIsBookmarkOpen] = useState(false)

  useEffect(() => {
    let mounted = true
    async function loadWorkspaces() {
      setLoading(true)
      setError(null)
      try {
        const items = await workspaceService.listAssigned()
        if (mounted) {
          setWorkspaces(items)
          if (items.length > 0) {
            setSelectedWorkspace(items[0])
          }
        }
      } catch (err) {
        if (mounted) {
          setError('Không thể tải danh sách workspace được phân công.')
        }
      } finally {
        if (mounted) setLoading(false)
      }
    }

    loadWorkspaces()
    return () => {
      mounted = false
    }
  }, [])

  return (
    <div className="h-screen w-screen flex overflow-hidden bg-slate-100">
      <WorkspaceSidebar
        workspaces={workspaces}
        selectedWorkspaceId={selectedWorkspace ? selectedWorkspace.workspace_id : null}
        onSelectWorkspace={(ws) => setSelectedWorkspace(ws)}
        onOpenBookmark={() => setIsBookmarkOpen(true)}
      />

      {/* Main Content Area matching sketch UI-06 */}
      <div className="flex-1 flex flex-col h-full overflow-hidden">
        {loading ? (
          <div className="flex-1 flex items-center justify-center bg-white text-slate-400 text-sm">
            Đang tải dữ liệu workspace...
          </div>
        ) : error ? (
          <div className="flex-1 flex items-center justify-center bg-white text-red-500 text-sm">
            {error}
          </div>
        ) : (
          <ConversationView workspace={selectedWorkspace} />
        )}
      </div>

      {/* Bookmark Modal */}
      <BookmarkModal
        isOpen={isBookmarkOpen}
        onClose={() => setIsBookmarkOpen(false)}
        workspaceTitle={selectedWorkspace?.company_name}
      />
    </div>
  )
}
