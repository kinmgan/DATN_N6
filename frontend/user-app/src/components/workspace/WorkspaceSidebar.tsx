import type { WorkspaceListItem } from '@/services/workspaceService'

interface WorkspaceSidebarProps {
  workspaces: WorkspaceListItem[]
  selectedWorkspaceId: string | null
  onSelectWorkspace: (workspace: WorkspaceListItem) => void
  onOpenBookmark: () => void
}

export function WorkspaceSidebar({
  workspaces,
  selectedWorkspaceId,
  onSelectWorkspace,
  onOpenBookmark,
}: WorkspaceSidebarProps) {
  return (
    <aside className="w-64 sm:w-72 shrink-0 border-r border-slate-300 bg-white flex flex-col h-full select-none">
      {/* Top Section matching sketch: Workspace + Xem bookmark */}
      <div className="p-4 border-b border-slate-300 flex flex-col gap-3">
        <h2 className="text-base font-semibold text-slate-900">Workspace</h2>
        <button
          type="button"
          onClick={onOpenBookmark}
          className="w-fit px-3.5 py-1.5 rounded-lg border border-slate-400 bg-white hover:bg-slate-50 text-xs font-medium text-slate-800 transition shadow-xs"
        >
          Xem bookmark
        </button>
      </div>

      {/* List of assigned workspaces matching sketch */}
      <div className="flex-1 overflow-y-auto p-4 space-y-4">
        {workspaces.length === 0 ? (
          <div className="py-8 text-center text-xs text-slate-400">
            Chưa có workspace nào được phân công.
          </div>
        ) : (
          workspaces.map((ws) => {
            const isSelected = ws.workspace_id === selectedWorkspaceId

            return (
              <div
                key={ws.workspace_id}
                onClick={() => onSelectWorkspace(ws)}
                className={`p-3 rounded-lg border transition-all cursor-pointer ${
                  isSelected
                    ? 'border-blue-500 bg-blue-100/70 text-blue-900 shadow-xs'
                    : 'border-slate-300 bg-white hover:border-slate-400 text-slate-700'
                }`}
                title={`Công ty: ${ws.company_name}`}
              >
                {/* ID của credit application - hiển thị trực tiếp không prefix App_ */}
                <div
                  className={`text-xs font-mono font-semibold break-all leading-relaxed ${
                    isSelected ? 'text-blue-900' : 'text-slate-800'
                  }`}
                >
                  {ws.credit_application_id}
                </div>
                <div className="text-[11px] text-slate-500 mt-1 truncate">
                  {ws.company_name}
                </div>
              </div>
            )
          })
        )}
      </div>
    </aside>
  )
}

