import type { ThreadDetailOut } from '@shared/index'
import {
  ArrowLeft,
  Check,
  Clock,
  FolderOpen,
  Loader2,
  MessageSquare,
  Pencil,
  Search,
  Sparkles,
  X,
} from 'lucide-react'
import { type KeyboardEvent, useEffect, useRef, useState } from 'react'
import { useNavigate } from 'react-router'
import { useWorkspaceStore } from '@/stores/workspace.store'

export interface ThreadHeaderProps {
  workspaceId: string
  workspaceTitle?: string | null
  thread: ThreadDetailOut | null
  isLoading?: boolean
  onRenameThread?: (newTitle: string) => Promise<void> | void
  isSidePanelOpen?: boolean
  onToggleSidePanel?: () => void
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
  onRenameThread,
  isSidePanelOpen = false,
  onToggleSidePanel,
}: ThreadHeaderProps) {
  const navigate = useNavigate()
  const isSidebarOpen = useWorkspaceStore((state) => state.isSidebarOpen)

  const [isEditing, setIsEditing] = useState(false)
  const [draftTitle, setDraftTitle] = useState('')
  const [isSavingTitle, setIsSavingTitle] = useState(false)
  const inputRef = useRef<HTMLInputElement | null>(null)

  const title =
    thread?.title ||
    (isLoading ? 'Đang tải cuộc trò chuyện...' : 'Cuộc trò chuyện không tiêu đề')
  const updatedTime = formatDateTime(thread?.updated_at ?? thread?.created_at)
  const turnCount = thread?.turns.length ?? 0

  useEffect(() => {
    setIsEditing(false)
    setIsSavingTitle(false)
  }, [thread?.thread_id])

  useEffect(() => {
    if (isEditing && inputRef.current) {
      inputRef.current.focus()
      inputRef.current.select()
    }
  }, [isEditing])

  function startEditing() {
    if (!thread || !onRenameThread || isLoading) return
    setDraftTitle(thread.title || '')
    setIsEditing(true)
  }

  function cancelEditing() {
    if (isSavingTitle) return
    setIsEditing(false)
    setDraftTitle(thread?.title || '')
  }

  async function saveTitle() {
    if (!thread || !onRenameThread || isSavingTitle) return
    const cleaned = draftTitle.trim()
    if (!cleaned || cleaned === (thread.title ?? '').trim()) {
      setIsEditing(false)
      return
    }

    setIsSavingTitle(true)
    try {
      await onRenameThread(cleaned)
      setIsEditing(false)
    } finally {
      setIsSavingTitle(false)
    }
  }

  function handleKeyDown(event: KeyboardEvent<HTMLInputElement>) {
    if (event.key === 'Enter') {
      event.preventDefault()
      void saveTitle()
    } else if (event.key === 'Escape') {
      event.preventDefault()
      cancelEditing()
    }
  }

  return (
    <header
      className={`shrink-0 h-16 border-b border-line/80 bg-surface-elevated/95 backdrop-blur-xs flex items-center justify-between gap-4 transition-all ${
        isSidebarOpen ? 'px-4 sm:px-6' : 'pl-14 pr-4 sm:pl-16 sm:pr-6'
      }`}
    >
      <div className="min-w-0 flex-1 flex items-center gap-3">
        <button
          type="button"
          onClick={() => navigate(`/workspaces/${workspaceId}`)}
          title="Quay lại Không gian thẩm định"
          aria-label="Quay lại Không gian thẩm định"
          className="p-2 rounded-xl border border-line bg-surface text-body hover:text-heading hover:bg-platinum/70 transition-colors cursor-pointer shrink-0"
        >
          <ArrowLeft className="w-4 h-4" />
        </button>

        <div className="min-w-0 flex-1">
          <div className="flex items-center gap-1.5 min-w-0">
            {isEditing ? (
              <div className="flex items-center gap-1.5 w-full max-w-md">
                <input
                  ref={inputRef}
                  type="text"
                  value={draftTitle}
                  disabled={isSavingTitle}
                  maxLength={500}
                  onChange={(e) => setDraftTitle(e.target.value)}
                  onKeyDown={handleKeyDown}
                  aria-label="Tiêu đề cuộc trò chuyện"
                  placeholder="Nhập tiêu đề cuộc trò chuyện..."
                  className="flex-1 min-w-0 rounded-lg border border-accent bg-surface px-2.5 py-1 text-sm font-semibold text-heading focus:outline-none focus:ring-2 focus:ring-accent/40 disabled:opacity-60"
                />
                <button
                  type="button"
                  onClick={() => void saveTitle()}
                  disabled={isSavingTitle || !draftTitle.trim()}
                  title="Lưu tiêu đề (Enter)"
                  aria-label="Lưu tiêu đề"
                  className="p-1.5 rounded-lg bg-brand text-brand-foreground hover:bg-brand-hover disabled:opacity-50 transition-colors cursor-pointer shrink-0"
                >
                  {isSavingTitle ? (
                    <Loader2 className="w-3.5 h-3.5 animate-spin" />
                  ) : (
                    <Check className="w-3.5 h-3.5" />
                  )}
                </button>
                <button
                  type="button"
                  onClick={cancelEditing}
                  disabled={isSavingTitle}
                  title="Hủy (Esc)"
                  aria-label="Hủy đổi tên"
                  className="p-1.5 rounded-lg border border-line bg-surface text-muted hover:text-heading hover:bg-platinum/70 disabled:opacity-50 transition-colors cursor-pointer shrink-0"
                >
                  <X className="w-3.5 h-3.5" />
                </button>
              </div>
            ) : (
              <div className="group flex items-center gap-1.5 min-w-0">
                <h1
                  onClick={thread && onRenameThread ? startEditing : undefined}
                  title={
                    thread && onRenameThread
                      ? `${title} (Bấm để đổi tên)`
                      : title
                  }
                  className={`text-sm sm:text-base font-semibold text-heading truncate ${
                    thread && onRenameThread
                      ? 'cursor-pointer hover:text-brand transition-colors'
                      : ''
                  }`}
                >
                  {title}
                </h1>
                {thread && onRenameThread && (
                  <button
                    type="button"
                    onClick={startEditing}
                    title="Đổi tên cuộc trò chuyện"
                    aria-label="Đổi tên cuộc trò chuyện"
                    className="p-1 rounded-md text-muted hover:text-heading hover:bg-platinum/70 opacity-75 group-hover:opacity-100 transition-all cursor-pointer shrink-0"
                  >
                    <Pencil className="w-3.5 h-3.5" />
                  </button>
                )}
              </div>
            )}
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

        {onToggleSidePanel && (
          <button
            type="button"
            onClick={onToggleSidePanel}
            aria-pressed={isSidePanelOpen}
            title="Tra cứu nguồn (Ctrl+K)"
            className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium border transition-colors cursor-pointer ${
              isSidePanelOpen
                ? 'bg-brand text-brand-foreground border-brand'
                : 'bg-surface text-body border-line hover:text-heading hover:bg-platinum/70'
            }`}
          >
            <Search className="w-3 h-3 shrink-0" />
            <span>Tra cứu nguồn (Ctrl+K)</span>
          </button>
        )}

        <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-semibold bg-champagne-light text-heading border border-accent/40">
          <Sparkles className="w-3 h-3 text-accent shrink-0" />
          <span>Trợ lý Thẩm định ReAct AI</span>
        </span>
      </div>
    </header>
  )
}

