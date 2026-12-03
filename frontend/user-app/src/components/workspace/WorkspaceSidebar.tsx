import type { ThreadOut } from '@shared/index'
import {
  AlertCircle,
  Check,
  Folder,
  FolderOpen,
  Loader2,
  LogOut,
  MessageSquare,
  PanelLeftClose,
  Pencil,
  RefreshCw,
  Search,
  ShieldCheck,
  SquarePen,
  X,
} from 'lucide-react'
import { type KeyboardEvent, useEffect, useState } from 'react'
import { useLocation, useNavigate, useParams } from 'react-router'
import { useAuthStore } from '@/stores/auth.store'
import { useConversationStore } from '@/stores/conversation.store'
import { useWorkspaceStore } from '@/stores/workspace.store'

const INITIAL_VISIBLE_THREADS = 5
const LOAD_MORE_THREADS_STEP = 10

function formatWorkspaceDisplayTitle(rawTitle: string): string {
  const cleaned = rawTitle.replace(/^Thẩm\s+định\s+/i, '').trim()
  return cleaned || rawTitle
}

export function WorkspaceSidebar() {
  const navigate = useNavigate()
  const location = useLocation()
  const { workspaceId: activeWorkspaceId, threadId: routeThreadId } = useParams<{
    workspaceId?: string
    threadId?: string
  }>()

  const { user, logout } = useAuthStore()
  const renameThread = useConversationStore((state) => state.renameThread)
  const {
    workspaces,
    isLoadingWorkspaces,
    workspacesError,
    threadsByWorkspace,
    loadingThreadsByWorkspace,
    isSidebarOpen,
    toggleSidebar,
    fetchWorkspaces,
    reset,
  } = useWorkspaceStore()

  const [editingThreadId, setEditingThreadId] = useState<string | null>(null)
  const [draftThreadTitle, setDraftThreadTitle] = useState('')
  const [savingThreadId, setSavingThreadId] = useState<string | null>(null)
  const [threadSearchQuery, setThreadSearchQuery] = useState('')
  const [visibleThreadsCount, setVisibleThreadsCount] = useState(INITIAL_VISIBLE_THREADS)

  useEffect(() => {
    setThreadSearchQuery('')
    setVisibleThreadsCount(INITIAL_VISIBLE_THREADS)
  }, [activeWorkspaceId])

  const searchParams = new URLSearchParams(location.search)
  const activeThreadId = routeThreadId ?? searchParams.get('threadId')

  function handleSelectWorkspace(workspaceId: string) {
    navigate(`/workspaces/${workspaceId}`, {
      state: { focusPrompt: true },
    })
  }

  function handleStartEditThread(thread: ThreadOut) {
    setEditingThreadId(thread.thread_id)
    setDraftThreadTitle(thread.title || '')
  }

  function handleCancelEditThread() {
    if (savingThreadId) return
    setEditingThreadId(null)
    setDraftThreadTitle('')
  }

  async function handleSaveThreadTitle(workspaceId: string, thread: ThreadOut) {
    if (savingThreadId) return
    const cleaned = draftThreadTitle.trim()
    if (!cleaned || cleaned === (thread.title ?? '').trim()) {
      setEditingThreadId(null)
      return
    }

    setSavingThreadId(thread.thread_id)
    try {
      await renameThread(workspaceId, thread.thread_id, cleaned)
      setEditingThreadId(null)
    } catch {
      // Giữ chế độ sửa nếu gặp lỗi tạm thời để chuyên viên có thể bấm lưu lại hoặc Esc
    } finally {
      setSavingThreadId(null)
    }
  }

  function handleThreadInputKeyDown(
    event: KeyboardEvent<HTMLInputElement>,
    workspaceId: string,
    thread: ThreadOut,
  ) {
    if (event.key === 'Enter') {
      event.preventDefault()
      void handleSaveThreadTitle(workspaceId, thread)
    } else if (event.key === 'Escape') {
      event.preventDefault()
      handleCancelEditThread()
    }
  }

  function handleLogout() {
    useConversationStore.getState().resetCurrentThread()
    reset()
    logout()
    navigate('/login', { replace: true })
  }

  const userInitial = user?.username ? user.username.charAt(0).toUpperCase() : 'A'

  return (
    <aside
      aria-label="Thanh điều hướng Không gian thẩm định"
      className={`shrink-0 h-full bg-surface border-r border-line flex flex-col transition-all duration-200 ease-in-out overflow-hidden ${isSidebarOpen ? 'w-72' : 'w-0 border-r-0'
        }`}
    >
      <div className="w-72 h-full flex flex-col">
        {/* Phần 1 — Header Sidebar */}
        <div className="h-14 px-3.5 flex items-center justify-between border-b border-line/70 shrink-0">
          <button
            type="button"
            onClick={() => navigate('/workspaces')}
            className="flex items-center gap-2.5 text-left group cursor-pointer focus:outline-none"
          >
            <div className="w-7 h-7 rounded-lg bg-brand text-brand-foreground flex items-center justify-center shadow-2xs">
              <ShieldCheck className="w-4 h-4 text-accent" />
            </div>
            <div className="leading-tight">
              <span className="block text-sm font-semibold text-heading tracking-tight">
                Credit AI
              </span>
              <span className="block text-[11px] text-muted">Analyst Workspace</span>
            </div>
          </button>

          <button
            type="button"
            onClick={toggleSidebar}
            title="Thu gọn thanh bên"
            aria-label="Thu gọn thanh bên"
            className="p-1.5 rounded-lg text-muted hover:text-heading hover:bg-platinum/70 transition-colors cursor-pointer"
          >
            <PanelLeftClose className="w-4 h-4" />
          </button>
        </div>

        {/* Phần 2 — Danh sách Workspace ("Không gian thẩm định") */}
        <div className="flex-1 overflow-y-auto px-2.5 py-3 space-y-1">
          <div className="px-2 pb-1.5 flex items-center justify-between">
            <span className="text-[11px] font-semibold uppercase tracking-wider text-muted">
              Không gian thẩm định
            </span>
            {workspaces.length > 0 && (
              <span className="text-[11px] font-medium text-muted bg-platinum/70 px-1.5 py-0.5 rounded-full">
                {workspaces.length}
              </span>
            )}
          </div>

          {isLoadingWorkspaces && workspaces.length === 0 ? (
            <div className="px-2.5 py-6 flex items-center gap-2 text-xs text-muted">
              <Loader2 className="w-4 h-4 animate-spin shrink-0" />
              <span>Đang tải danh sách...</span>
            </div>
          ) : workspacesError && workspaces.length === 0 ? (
            <div className="mx-1.5 p-3 rounded-lg border border-red-200 bg-red-50/80 text-xs text-red-700 space-y-2">
              <div className="flex items-start gap-1.5">
                <AlertCircle className="w-3.5 h-3.5 mt-0.5 shrink-0" />
                <span>{workspacesError}</span>
              </div>
              <button
                type="button"
                onClick={() => void fetchWorkspaces()}
                className="inline-flex items-center gap-1 font-medium text-red-700 hover:underline cursor-pointer"
              >
                <RefreshCw className="w-3 h-3" />
                <span>Thử lại</span>
              </button>
            </div>
          ) : workspaces.length === 0 ? (
            <div className="px-2.5 py-6 text-xs text-muted leading-relaxed">
              Chưa có Không gian thẩm định nào được phân công cho tài khoản của bạn.
            </div>
          ) : (
            <ul className="space-y-1">
              {workspaces.map((ws) => {
                const isActive = activeWorkspaceId === ws.workspace_id
                const threads = threadsByWorkspace[ws.workspace_id] ?? []
                const isLoadingThreads = Boolean(loadingThreadsByWorkspace[ws.workspace_id])
                const IconComponent = isActive ? FolderOpen : Folder
                const displayTitle = formatWorkspaceDisplayTitle(ws.title)
                const normalizedSearch = threadSearchQuery.trim().toLowerCase()
                const filteredThreads =
                  isActive && normalizedSearch
                    ? threads.filter((thread) =>
                        (thread.title || 'Cuộc trò chuyện không tiêu đề')
                          .toLowerCase()
                          .includes(normalizedSearch),
                      )
                    : threads
                const visibleThreads = filteredThreads.slice(0, visibleThreadsCount)
                const remainingThreadsCount = Math.max(
                  0,
                  filteredThreads.length - visibleThreads.length,
                )

                return (
                  <li key={ws.workspace_id} className="select-none">
                    {/* Dòng Workspace */}
                    <div
                      className={`group relative flex items-start justify-between gap-1 rounded-xl px-2.5 py-2 text-[13px] transition-colors ${isActive
                        ? 'bg-platinum text-heading font-medium'
                        : 'text-body hover:bg-platinum/60 hover:text-heading'
                        }`}
                    >
                      <button
                        type="button"
                        onClick={() => handleSelectWorkspace(ws.workspace_id)}
                        title={ws.title}
                        className="flex-1 min-w-0 flex items-start gap-2.5 text-left cursor-pointer focus:outline-none"
                      >
                        <IconComponent
                          className={`w-4 h-4 mt-0.5 shrink-0 ${isActive ? 'text-brand' : 'text-muted group-hover:text-body'
                            }`}
                        />
                        <span className="line-clamp-2 leading-snug">{displayTitle}</span>
                      </button>

                      {/* Nút tạo cuộc trò chuyện nhanh khi hover */}
                      <button
                        type="button"
                        onClick={(e) => {
                          e.stopPropagation()
                          handleSelectWorkspace(ws.workspace_id)
                        }}
                        title="Tạo cuộc trò chuyện mới trong dự án"
                        aria-label={`Tạo cuộc trò chuyện mới trong ${ws.title}`}
                        className="opacity-0 group-hover:opacity-100 focus:opacity-100 p-1 rounded-md text-muted hover:text-heading hover:bg-surface-elevated/80 transition-opacity cursor-pointer shrink-0"
                      >
                        <SquarePen className="w-3.5 h-3.5" />
                      </button>
                    </div>

                    {/* Accordion: Xổ danh sách cuộc trò chuyện con khi Workspace đang được chọn */}
                    {isActive && (
                      <div className="mt-1.5 ml-3.5 pl-3 border-l border-line/90 space-y-1.5 py-1">
                        {/* Ô lọc nhanh khi có nhiều cuộc trò chuyện */}
                        {threads.length >= 5 && (
                          <div className="relative">
                            <Search className="w-3.5 h-3.5 text-muted absolute left-2.5 top-1/2 -translate-y-1/2 pointer-events-none" />
                            <input
                              type="text"
                              value={threadSearchQuery}
                              onChange={(e) => {
                                setThreadSearchQuery(e.target.value)
                                setVisibleThreadsCount(INITIAL_VISIBLE_THREADS)
                              }}
                              placeholder="Lọc cuộc trò chuyện..."
                              aria-label="Lọc cuộc trò chuyện"
                              className="w-full rounded-lg border border-line/70 bg-surface-elevated/80 pl-8 pr-7 py-1.5 text-xs text-heading placeholder:text-muted focus:outline-none focus:border-brand/50 focus:bg-surface-elevated transition-colors"
                            />
                            {threadSearchQuery && (
                              <button
                                type="button"
                                onClick={() => {
                                  setThreadSearchQuery('')
                                  setVisibleThreadsCount(INITIAL_VISIBLE_THREADS)
                                }}
                                aria-label="Xóa bộ lọc"
                                className="absolute right-1.5 top-1/2 -translate-y-1/2 p-0.5 rounded text-muted hover:text-heading cursor-pointer"
                              >
                                <X className="w-3 h-3" />
                              </button>
                            )}
                          </div>
                        )}

                        {isLoadingThreads && threads.length === 0 ? (
                          <div className="px-2 py-2 flex items-center gap-1.5 text-xs text-muted">
                            <Loader2 className="w-3 h-3 animate-spin shrink-0" />
                            <span>Đang tải hội thoại...</span>
                          </div>
                        ) : threads.length === 0 ? (
                          <div className="px-2 py-2 text-xs text-muted italic">
                            Chưa có cuộc trò chuyện
                          </div>
                        ) : filteredThreads.length === 0 ? (
                          <div className="px-2 py-2 text-xs text-muted italic">
                            Không tìm thấy cuộc trò chuyện phù hợp
                          </div>
                        ) : (
                          <div className="space-y-1 pt-0.5">
                            {visibleThreads.map((thread) => {
                              const isThreadActive = activeThreadId === thread.thread_id
                              const isEditingThis = editingThreadId === thread.thread_id
                              const isSavingThis = savingThreadId === thread.thread_id

                              if (isEditingThis) {
                                return (
                                  <div
                                    key={thread.thread_id}
                                    className="flex items-center gap-1 px-1.5 py-1 rounded-md bg-surface-elevated border border-accent/70"
                                  >
                                    <input
                                      type="text"
                                      autoFocus
                                      value={draftThreadTitle}
                                      disabled={isSavingThis}
                                      maxLength={500}
                                      onChange={(e) => setDraftThreadTitle(e.target.value)}
                                      onKeyDown={(e) =>
                                        handleThreadInputKeyDown(e, ws.workspace_id, thread)
                                      }
                                      aria-label="Tiêu đề cuộc trò chuyện"
                                      className="flex-1 min-w-0 bg-transparent text-xs font-medium text-heading focus:outline-none"
                                    />
                                    <button
                                      type="button"
                                      onClick={() =>
                                        void handleSaveThreadTitle(ws.workspace_id, thread)
                                      }
                                      disabled={isSavingThis || !draftThreadTitle.trim()}
                                      title="Lưu tiêu đề (Enter)"
                                      aria-label="Lưu tiêu đề"
                                      className="p-0.5 rounded text-brand hover:bg-platinum/70 disabled:opacity-40 cursor-pointer shrink-0"
                                    >
                                      {isSavingThis ? (
                                        <Loader2 className="w-3 h-3 animate-spin" />
                                      ) : (
                                        <Check className="w-3 h-3" />
                                      )}
                                    </button>
                                    <button
                                      type="button"
                                      onClick={handleCancelEditThread}
                                      disabled={isSavingThis}
                                      title="Hủy (Esc)"
                                      aria-label="Hủy đổi tên"
                                      className="p-0.5 rounded text-muted hover:text-heading hover:bg-platinum/70 disabled:opacity-40 cursor-pointer shrink-0"
                                    >
                                      <X className="w-3 h-3" />
                                    </button>
                                  </div>
                                )
                              }

                              return (
                                <div
                                  key={thread.thread_id}
                                  className={`group/thread flex items-center justify-between gap-1 rounded-lg transition-colors ${
                                    isThreadActive
                                      ? 'bg-platinum/90 text-heading font-medium'
                                      : 'text-muted hover:text-heading hover:bg-platinum/50'
                                  }`}
                                >
                                  <button
                                    type="button"
                                    onClick={() =>
                                      navigate(
                                        `/workspaces/${ws.workspace_id}/threads/${encodeURIComponent(
                                          thread.thread_id,
                                        )}`,
                                      )
                                    }
                                    title={thread.title || 'Cuộc trò chuyện không tiêu đề'}
                                    className="min-w-0 flex-1 flex items-center gap-2 px-2 py-2 text-xs text-left cursor-pointer"
                                  >
                                    <MessageSquare className="w-3.5 h-3.5 shrink-0 opacity-70" />
                                    <span className="truncate">
                                      {thread.title || 'Cuộc trò chuyện không tiêu đề'}
                                    </span>
                                  </button>

                                  <button
                                    type="button"
                                    onClick={(e) => {
                                      e.stopPropagation()
                                      handleStartEditThread(thread)
                                    }}
                                    title="Đổi tên cuộc trò chuyện"
                                    aria-label="Đổi tên cuộc trò chuyện"
                                    className="opacity-0 group-hover/thread:opacity-100 focus:opacity-100 p-1 mr-1 rounded text-muted hover:text-heading hover:bg-surface-elevated/80 transition-opacity cursor-pointer shrink-0"
                                  >
                                    <Pencil className="w-3 h-3" />
                                  </button>
                                </div>
                              )
                            })}

                            {/* Nút Xem thêm / Thu gọn để sidebar không bị dài ngoằng */}
                            {(remainingThreadsCount > 0 ||
                              visibleThreadsCount > INITIAL_VISIBLE_THREADS) && (
                              <div className="flex items-center gap-1.5 pt-1">
                                {remainingThreadsCount > 0 && (
                                  <button
                                    type="button"
                                    onClick={() =>
                                      setVisibleThreadsCount(
                                        (prev) => prev + LOAD_MORE_THREADS_STEP,
                                      )
                                    }
                                    className="flex-1 px-2 py-1.5 rounded-lg text-xs font-medium text-muted hover:text-heading hover:bg-platinum/60 text-left transition-colors cursor-pointer"
                                  >
                                    Xem thêm ({remainingThreadsCount})
                                  </button>
                                )}
                                {visibleThreadsCount > INITIAL_VISIBLE_THREADS && (
                                  <button
                                    type="button"
                                    onClick={() =>
                                      setVisibleThreadsCount(INITIAL_VISIBLE_THREADS)
                                    }
                                    className="px-2 py-1.5 rounded-lg text-xs text-muted hover:text-heading hover:bg-platinum/60 transition-colors cursor-pointer shrink-0"
                                  >
                                    Thu gọn
                                  </button>
                                )}
                              </div>
                            )}
                          </div>
                        )}
                      </div>
                    )}
                  </li>
                )
              })}
            </ul>
          )}
        </div>

        {/* Phần 3 — Footer Tài khoản (Góc dưới cùng bên trái) */}
        <div className="p-3 border-t border-line/80 bg-surface shrink-0">
          <div className="flex items-center justify-between gap-2 rounded-lg p-1.5">
            <div className="flex items-center gap-2.5 min-w-0">
              <div className="w-8 h-8 rounded-full bg-brand text-brand-foreground flex items-center justify-center text-xs font-semibold shrink-0">
                {userInitial}
              </div>
              <div className="min-w-0">
                <p className="text-xs font-semibold text-heading truncate">
                  {user?.username ?? 'Analyst'}
                </p>
                <p className="text-[11px] text-muted truncate">
                  {user?.email ?? 'Chuyên viên thẩm định'}
                </p>
              </div>
            </div>

            <button
              type="button"
              onClick={handleLogout}
              title="Đăng xuất"
              aria-label="Đăng xuất"
              className="p-2 rounded-lg text-muted hover:text-red-600 hover:bg-red-50 transition-colors cursor-pointer shrink-0"
            >
              <LogOut className="w-4 h-4" />
            </button>
          </div>
        </div>
      </div>
    </aside>
  )
}
