import type { ThreadDetailOut } from '@shared/index'
import { ArrowLeft, Clock, FolderOpen, MessageSquare, Sparkles } from 'lucide-react'
import { useNavigate } from 'react-router'
import { useWorkspaceStore } from '@/stores/workspace.store'

export interface ThreadHeaderProps {
  workspaceId: string
  workspaceTitle?: string | null
  thread: ThreadDetailOut | null
  isLoading?: boolean
}

function formatDateTime(isoDate?: string | null): string {
  if (!isoDate) return ''
  const date = new Date(isoDate)
  if (Number.isNaN(date.getTime())) return ''
  const hours = String(date.getHours()).padStart(2, '0')
  const minutes = String(date.getMinutes()).padStart(2, '0')
  const day = date.getDate()
  const month = date.getMonth() + 1
  return `${hours}:${minutes} · ${day} thg ${month}`
}

export function ThreadHeader({
  workspaceId,
  workspaceTitle,
  thread,
  isLoading = false,
}: ThreadHeaderProps) {
  const navigate = useNavigate()
  const isSidebarOpen = useWorkspaceStore((state) => state.isSidebarOpen)

  const title =
    thread?.title ||
    (isLoading ? 'Đang tải cuộc trò chuyện...' : 'Cuộc trò chuyện không tiêu đề')
  const updatedTime = formatDateTime(thread?.updated_at ?? thread?.created_at)
  const turnCount = thread?.turns.length ?? 0

  return (
    <header
      className={`shrink-0 h-16 border-b border-line/80 bg-surface-elevated/95 backdrop-blur-xs flex items-center justify-between gap-4 transition-all ${
        isSidebarOpen ? 'px-4 sm:px-6' : 'pl-14 pr-4 sm:pl-16 sm:pr-6'
      }`}
    >
      <div className="min-w-0 flex items-center gap-3">
        <button
          type="button"
          onClick={() => navigate(`/workspaces/${workspaceId}`)}
          title="Quay lại Không gian thẩm định"
          aria-label="Quay lại Không gian thẩm định"
          className="p-2 rounded-xl border border-line bg-surface text-body hover:text-heading hover:bg-platinum/70 transition-colors cursor-pointer shrink-0"
        >
          <ArrowLeft className="w-4 h-4" />
        </button>

        <div className="min-w-0">
          <div className="flex items-center gap-2">
            <h1 className="text-sm sm:text-base font-semibold text-heading truncate">
              {title}
            </h1>
          </div>

          <div className="flex items-center gap-2 text-xs text-muted truncate">
            {workspaceTitle && (
              <span className="inline-flex items-center gap-1 truncate max-w-[200px] sm:max-w-xs">
                <FolderOpen className="w-3 h-3 text-accent shrink-0" />
                <span className="truncate">{workspaceTitle}</span>
              </span>
            )}
            {workspaceTitle && updatedTime && <span aria-hidden="true">·</span>}
            {updatedTime && (
              <span className="inline-flex items-center gap-1 shrink-0">
                <Clock className="w-3 h-3 shrink-0" />
                <span>Cập nhật {updatedTime}</span>
              </span>
            )}
          </div>
        </div>
      </div>

      <div className="flex items-center gap-2 shrink-0">
        {thread && (
          <span className="hidden sm:inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium bg-surface text-body border border-line">
            <MessageSquare className="w-3 h-3 text-muted" />
            <span>{turnCount} lượt trao đổi</span>
          </span>
        )}

        <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-semibold bg-champagne-light text-heading border border-accent/40">
          <Sparkles className="w-3 h-3 text-accent shrink-0" />
          <span>Mô phỏng</span>
        </span>
      </div>
    </header>
  )
}

