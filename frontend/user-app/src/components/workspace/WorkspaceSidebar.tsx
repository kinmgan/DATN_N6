import type { ThreadOut } from '@shared/index'
import {
  AlertCircle,
  Check,
  ClipboardList,
  FileText,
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

/** Chuẩn hóa để tìm kiếm không phân biệt hoa/thường và dấu tiếng Việt ("von dieu le" khớp "Vốn điều lệ"). */
function foldForSearch(text: string): string {
  return text
    .normalize('NFD')
    .replace(/[̀-ͯ]/g, '')
    .replace(/đ/gi, 'd')
    .toLowerCase()
}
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
    totalThreadsByWorkspace,
    hasMoreThreadsByWorkspace,
    loadingThreadsByWorkspace,
    loadingMoreThreadsByWorkspace,
    isSidebarOpen,
    toggleSidebar,
    fetchWorkspaces,
    fetchWorkspaceThreads,
    loadMoreWorkspaceThreads,
    reset,
  } = useWorkspaceStore()

  const [editingThreadId, setEditingThreadId] = useState<string | null>(null)
  const [draftThreadTitle, setDraftThreadTitle] = useState('')
  const [savingThreadId, setSavingThreadId] = useState<string | null>(null)
  const [threadFilterState, setThreadFilterState] = useState<{
    workspaceId?: string
    query: string
    visibleCount: number
  }>({
    workspaceId: activeWorkspaceId,
    query: '',
    visibleCount: INITIAL_VISIBLE_THREADS,
  })

  // Thread mới xuất hiện ở đầu danh sách trong workspace đang mở -> xóa ô tìm kiếm để thread mới luôn thấy được
  const activeThreads = activeWorkspaceId ? threadsByWorkspace[activeWorkspaceId] : undefined
  const activeTotalThreads = activeWorkspaceId
    ? (totalThreadsByWorkspace[activeWorkspaceId] ?? activeThreads?.length ?? 0)
    : 0
  const activeNewestThreadId = activeThreads?.[0]?.thread_id ?? null
  const [seenThreadHead, setSeenThreadHead] = useState({
    workspaceId: activeWorkspaceId,
    isLoaded: activeThreads !== undefined,
    total: activeTotalThreads,
    newestThreadId: activeNewestThreadId,
  })
  if (
    seenThreadHead.workspaceId !== activeWorkspaceId ||
    seenThreadHead.isLoaded !== (activeThreads !== undefined) ||
    seenThreadHead.total !== activeTotalThreads ||
    seenThreadHead.newestThreadId !== activeNewestThreadId
  ) {
    const newThreadInsertedAtHead =
      seenThreadHead.workspaceId === activeWorkspaceId &&
      seenThreadHead.isLoaded &&
      activeTotalThreads > seenThreadHead.total &&
      activeNewestThreadId !== null &&
      activeNewestThreadId !== seenThreadHead.newestThreadId
    setSeenThreadHead({
      workspaceId: activeWorkspaceId,
      isLoaded: activeThreads !== undefined,
      total: activeTotalThreads,
      newestThreadId: activeNewestThreadId,
    })
    if (newThreadInsertedAtHead) {
      setThreadFilterState({
        workspaceId: activeWorkspaceId,
        query: '',
        visibleCount: INITIAL_VISIBLE_THREADS,
      })
    }
  }

  const threadSearchQuery =
    threadFilterState.workspaceId === activeWorkspaceId ? threadFilterState.query : ''
  const visibleThreadsCount =
    threadFilterState.workspaceId === activeWorkspaceId
      ? threadFilterState.visibleCount
      : INITIAL_VISIBLE_THREADS

  useEffect(() => {
    if (!activeWorkspaceId) return
    const state = useWorkspaceStore.getState()
    if (
      state.threadsByWorkspace[activeWorkspaceId] === undefined &&
      !state.loadingThreadsByWorkspace[activeWorkspaceId]
    ) {
      void fetchWorkspaceThreads(activeWorkspaceId).catch(() => {
        // Bỏ qua lỗi phụ ở Sidebar
      })
    }
  }, [activeWorkspaceId, fetchWorkspaceThreads])

  const searchParams = new URLSearchParams(location.search)
  const activeThreadId = routeThreadId ?? searchParams.get('threadId')

  function handleSelectWorkspace(workspaceId: string) {
    navigate(`/workspaces/${encodeURIComponent(workspaceId)}/appraisal`)
  }

  function handleOpenWorkspaceHub(workspaceId: string) {
    navigate(`/workspaces/${encodeURIComponent(workspaceId)}`, {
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
      className={`print:hidden theme-teal shrink-0 h-full bg-surface border-r border-line/60 flex flex-col transition-all duration-200 ease-in-out overflow-hidden ${isSidebarOpen ? 'w-72' : 'w-0 border-r-0'
        }`}
    >
      <div className="w-72 h-full flex flex-col">
        {/* Phần 1 — Header Sidebar */}
        <div className="h-16 px-4 flex items-center justify-between shrink-0">
          <button
            type="button"
            onClick={() => navigate('/workspaces')}
            className="flex items-center gap-3 text-left cursor-pointer focus:outline-none"
          >
            <span className="w-9 h-9 rounded-xl bg-brand text-brand-foreground flex items-center justify-center shadow-xs shrink-0">
              <ShieldCheck className="w-5 h-5" />
            </span>
            <span className="leading-tight">
              <span className="block text-[15px] font-bold text-heading tracking-tight">Credit AI</span>
              <span className="block text-xs text-muted">Analyst Workspace</span>
            </span>
          </button>

          <button
            type="button"
            onClick={toggleSidebar}
            title="Thu gọn thanh bên"
            aria-label="Thu gọn thanh bên"
            className="p-1 rounded-md text-muted hover:text-heading hover:bg-platinum/35 transition-colors cursor-pointer"
          >
            <PanelLeftClose className="w-4 h-4" />
          </button>
        </div>

        {/* Phần 2 — Danh sách Workspace ("Không gian thẩm định") */}
        <div className="flex-1 overflow-y-auto px-3 py-4 space-y-1.5">
          <div className="px-2 pb-1.5 flex items-center justify-between">
            <span className="text-sm font-semibold text-muted">
              Không gian thẩm định
            </span>
          </div>

          {isLoadingWorkspaces && workspaces.length === 0 ? (
            <div className="px-2.5 py-6 flex items-center gap-2 text-xs text-muted">
              <Loader2 className="w-4 h-4 animate-spin shrink-0" />
              <span>Đang tải danh sách...</span>
            </div>
          ) : workspacesError && workspaces.length === 0 ? (
            <div className="mx-1.5 p-3 rounded-lg border border-red-300/40 bg-red-500/10 text-xs text-red-200 space-y-2">
              <div className="flex items-start gap-1.5">
                <AlertCircle className="w-3.5 h-3.5 mt-0.5 shrink-0" />
                <span>{workspacesError}</span>
              </div>
              <button
                type="button"
                onClick={() => void fetchWorkspaces()}
                className="inline-flex items-center gap-1 font-medium text-red-200 hover:underline cursor-pointer"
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
                const encodedWsId = encodeURIComponent(ws.workspace_id)
                const isAppraisalActive =
                  isActive &&
                  location.pathname.startsWith(`/workspaces/${encodedWsId}/appraisal`)
                const isHubActive =
                  isActive &&
                  (location.pathname === `/workspaces/${encodedWsId}` ||
                    location.pathname === `/workspaces/${encodedWsId}/`)
                const threads = threadsByWorkspace[ws.workspace_id] ?? []
                const totalThreads = totalThreadsByWorkspace[ws.workspace_id] ?? threads.length
                const hasMoreServerThreads = Boolean(hasMoreThreadsByWorkspace[ws.workspace_id])
                const isLoadingThreads = Boolean(loadingThreadsByWorkspace[ws.workspace_id])
                const isLoadingMoreThreads = Boolean(
                  loadingMoreThreadsByWorkspace[ws.workspace_id],
                )
                const displayTitle = formatWorkspaceDisplayTitle(ws.title)
                const IconComponent = isActive ? FolderOpen : Folder
                const normalizedSearch = foldForSearch(threadSearchQuery.trim())
                const filteredThreads =
                  isActive && normalizedSearch
                    ? threads.filter((thread) =>
                        foldForSearch(thread.title || 'Cuộc trò chuyện không tiêu đề').includes(
                          normalizedSearch,
                        ),
                      )
                    : threads
                const visibleThreads = filteredThreads.slice(0, visibleThreadsCount)
                const totalMatchingOrAll =
                  isActive && normalizedSearch
                    ? filteredThreads.length
                    : Math.max(totalThreads, filteredThreads.length)
                const remainingThreadsCount = Math.max(
                  0,
                  totalMatchingOrAll - visibleThreads.length,
                )

                return (
                  <li key={ws.workspace_id} className="select-none">
                    {/* Dòng Workspace */}
                    <div
                      className={`group relative flex items-start justify-between gap-1 rounded-xl border px-3 py-2.5 text-sm transition-colors ${isActive
                        ? 'bg-platinum/80 border-white/15 text-brand font-semibold'
                        : 'border-transparent text-heading font-medium hover:bg-platinum/40'
                        }`}
                    >
                      <button
                        type="button"
                        onClick={() => handleSelectWorkspace(ws.workspace_id)}
                        title={ws.title}
                        className="flex-1 min-w-0 flex items-start gap-3 text-left cursor-pointer focus:outline-none"
                      >
                        <IconComponent
                          className={`w-5 h-5 mt-px shrink-0 ${isActive ? 'text-brand' : 'text-muted'}`}
                        />
                        <span className="line-clamp-2 leading-snug">{displayTitle}</span>
                      </button>

                      {/* Nút tạo cuộc trò chuyện nhanh khi hover */}
                      <button
                        type="button"
                        onClick={(e) => {
                          e.stopPropagation()
                          handleOpenWorkspaceHub(ws.workspace_id)
                        }}
                        title="Hỏi đáp & tạo cuộc trò chuyện mới"
                        aria-label={`Tạo cuộc trò chuyện mới trong ${ws.title}`}
                        className="opacity-0 group-hover:opacity-100 focus:opacity-100 p-1 rounded text-muted hover:text-heading transition-opacity cursor-pointer shrink-0"
                      >
                        <SquarePen className="w-3.5 h-3.5" />
                      </button>
                    </div>

                    {/* Accordion: Chức năng chính & danh sách cuộc trò chuyện khi Workspace đang mở */}
                    {isActive && (
                      <div className="mt-1.5 ml-5 pl-3 border-l border-line space-y-1 py-1">
                        {/* Lối vào cố định: Báo cáo thẩm định (nổi bật) & Hỏi đáp / Tra cứu */}
                        <div className="space-y-1 pb-1.5 mb-1 border-b border-line/70">
                          <button
                            type="button"
                            onClick={() => handleSelectWorkspace(ws.workspace_id)}
                            className={`w-full flex items-center gap-2 px-2.5 py-2 rounded-lg text-[13px] text-left transition-colors cursor-pointer ${
                              isAppraisalActive
                                ? 'bg-brand text-brand-foreground font-semibold shadow-2xs'
                                : 'bg-brand/15 text-brand border border-brand/30 hover:bg-brand/25 font-semibold'
                            }`}
                          >
                            <ClipboardList className="w-3.5 h-3.5 shrink-0" />
                            <span className="truncate">Báo cáo thẩm định</span>
                          </button>

                          <button
                            type="button"
                            onClick={() => handleOpenWorkspaceHub(ws.workspace_id)}
                            className={`w-full flex items-center gap-2 px-2.5 py-1.5 rounded-lg text-[13px] text-left transition-colors cursor-pointer ${
                              isHubActive
                                ? 'bg-platinum/80 text-brand font-semibold'
                                : 'text-body hover:text-heading hover:bg-platinum/40'
                            }`}
                          >
                            <FileText className="w-3.5 h-3.5 shrink-0 opacity-85" />
                            <span className="truncate">Hỏi đáp & Tra cứu hồ sơ</span>
                          </button>
                        </div>
                        {/* Ô lọc nhanh khi có nhiều cuộc trò chuyện */}
                        {threads.length >= 5 && (
                          <div className="relative mb-1.5">
                            <Search className="w-3.5 h-3.5 text-muted absolute left-2.5 top-1/2 -translate-y-1/2 pointer-events-none" />
                            <input
                              type="text"
                              value={threadSearchQuery}
                              onChange={(e) => {
                                setThreadFilterState({
                                  workspaceId: activeWorkspaceId,
                                  query: e.target.value,
                                  visibleCount: INITIAL_VISIBLE_THREADS,
                                })
                              }}
                              placeholder="Lọc cuộc trò chuyện..."
                              aria-label="Lọc cuộc trò chuyện"
                              className="w-full rounded-lg border border-line bg-platinum/30 pl-8 pr-7 py-1.5 text-[13px] text-heading placeholder:text-muted focus:outline-none focus:border-brand/60 transition-colors"
                            />
                            {threadSearchQuery && (
                              <button
                                type="button"
                                onClick={() => {
                                  setThreadFilterState({
                                    workspaceId: activeWorkspaceId,
                                    query: '',
                                    visibleCount: INITIAL_VISIBLE_THREADS,
                                  })
                                }}
                                aria-label="Xóa bộ lọc"
                                className="absolute right-1 top-1/2 -translate-y-1/2 p-0.5 rounded text-muted hover:text-heading cursor-pointer"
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
                                    className="flex items-center gap-1 px-2 py-1 border-b border-brand/60"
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
                                      ? 'bg-platinum/80 text-brand font-semibold'
                                      : 'text-body hover:text-heading hover:bg-platinum/40'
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
                                    className="min-w-0 flex-1 flex items-center gap-2 px-2.5 py-2 text-[13px] text-left cursor-pointer"
                                  >
                                    <MessageSquare className="w-3.5 h-3.5 shrink-0 opacity-80" />
                                    <span className="block truncate">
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
                                    className="opacity-0 group-hover/thread:opacity-100 focus:opacity-100 p-1 mr-0.5 rounded text-muted hover:text-heading transition-opacity cursor-pointer shrink-0"
                                  >
                                    <Pencil className="w-3 h-3" />
                                  </button>
                                </div>
                              )
                            })}

                            {/* Nút Xem thêm / Thu gọn để sidebar không bị dài ngoằng */}
                            {(remainingThreadsCount > 0 ||
                              (Boolean(normalizedSearch) && hasMoreServerThreads) ||
                              visibleThreadsCount > INITIAL_VISIBLE_THREADS) && (
                              <div className="flex items-center gap-2 pt-0.5">
                                {(remainingThreadsCount > 0 ||
                                  (Boolean(normalizedSearch) && hasMoreServerThreads)) && (
                                  <button
                                    type="button"
                                    disabled={isLoadingMoreThreads}
                                    onClick={() => {
                                      const nextVisible =
                                        visibleThreadsCount + LOAD_MORE_THREADS_STEP
                                      setThreadFilterState({
                                        workspaceId: activeWorkspaceId,
                                        query: threadSearchQuery,
                                        visibleCount: nextVisible,
                                      })
                                      if (
                                        hasMoreServerThreads &&
                                        (nextVisible > threads.length ||
                                          Boolean(normalizedSearch))
                                      ) {
                                        void loadMoreWorkspaceThreads(ws.workspace_id).catch(
                                          () => {},
                                        )
                                      }
                                    }}
                                    className="inline-flex items-center gap-1.5 px-2 py-1 text-xs font-medium text-muted hover:text-heading text-left disabled:opacity-50 transition-colors cursor-pointer"
                                  >
                                    {isLoadingMoreThreads && (
                                      <Loader2 className="w-3 h-3 animate-spin shrink-0" />
                                    )}
                                    <span>
                                      {remainingThreadsCount > 0
                                        ? `Xem thêm (${remainingThreadsCount})`
                                        : 'Tải thêm từ máy chủ'}
                                    </span>
                                  </button>
                                )}
                                {visibleThreadsCount > INITIAL_VISIBLE_THREADS && (
                                  <button
                                    type="button"
                                    onClick={() =>
                                      setThreadFilterState({
                                        workspaceId: activeWorkspaceId,
                                        query: threadSearchQuery,
                                        visibleCount: INITIAL_VISIBLE_THREADS,
                                      })
                                    }
                                    className="px-2 py-1 text-xs text-muted hover:text-heading transition-colors cursor-pointer shrink-0"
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
        <div className="px-4 py-3.5 shrink-0">
          <div className="flex items-center justify-between gap-2">
            <div className="min-w-0 flex items-center gap-3">
              <div className="w-9 h-9 rounded-full bg-brand text-brand-foreground flex items-center justify-center text-sm font-bold shrink-0">
                {userInitial}
              </div>
              <div className="min-w-0">
                <p className="text-sm font-semibold text-heading truncate">
                  {user?.username ?? 'Analyst'}
                </p>
                <p className="text-xs text-muted truncate">
                  {user?.email ?? 'Chuyên viên thẩm định'}
                </p>
              </div>
            </div>

            <button
              type="button"
              onClick={handleLogout}
              title="Đăng xuất"
              aria-label="Đăng xuất"
              className="p-1.5 rounded-md text-muted hover:text-red-300 hover:bg-red-400/10 transition-colors cursor-pointer shrink-0"
            >
              <LogOut className="w-4 h-4" />
            </button>
          </div>
        </div>
      </div>
    </aside>
  )
}
