import type {
  WorkspaceBookmarkOut,
  WorkspaceOut,
  WorkspaceStatus,
} from '@shared/index'
import {
  AlertCircle,
  ArrowUpRight,
  Bookmark,
  FolderOpen,
  Loader2,
  MessageSquare,
  Pencil,
  Search,
  StickyNote,
  Trash2,
  X,
} from 'lucide-react'
import { useEffect, useState } from 'react'
import { Navigate, useLocation, useNavigate, useParams } from 'react-router'
import {
  BookmarkModal,
  type BookmarkModalTarget,
} from '@/components/conversation/BookmarkModal'
import { ChatPromptBox } from '@/components/workspace/ChatPromptBox'
import { getErrorMessage } from '@/lib/api-client'
import { workspaceService } from '@/services/workspace.service'
import { useConversationStore } from '@/stores/conversation.store'
import { useWorkspaceStore } from '@/stores/workspace.store'

type WorkspaceTab = 'threads' | 'bookmarks'

function formatShortDate(isoDate: string): string {
  const date = new Date(isoDate)
  if (Number.isNaN(date.getTime())) {
    return ''
  }
  const day = date.getDate()
  const month = date.getMonth() + 1
  return `${day} thg ${month}`
}

function getStatusBadgeStyle(status: WorkspaceStatus): {
  label: string
  className: string
} {
  switch (status) {
    case 'READY':
      return {
        label: 'READY',
        className: 'bg-champagne-light text-heading border-accent/40',
      }
    case 'CREATED':
      return {
        label: 'CREATED',
        className: 'bg-surface text-muted border-line',
      }
    case 'CLOSED':
      return {
        label: 'CLOSED',
        className: 'bg-platinum text-muted border-line',
      }
  }
}

export default function WorkspaceDetailPage() {
  const { workspaceId } = useParams<{ workspaceId: string }>()
  const location = useLocation()
  const navigate = useNavigate()

  const {
    workspaces,
    threadsByWorkspace,
    loadingThreadsByWorkspace,
    bookmarksByWorkspace,
    loadingBookmarksByWorkspace,
    fetchWorkspaceThreads,
    fetchWorkspaceBookmarks,
  } = useWorkspaceStore()

  const {
    isCreatingThread,
    createThreadAndNavigate,
    saveTurnBookmark,
    removeTurnBookmark,
  } = useConversationStore()

  const [createThreadError, setCreateThreadError] = useState<string | null>(null)
  const [bookmarkSearchQuery, setBookmarkSearchQuery] = useState('')
  const [editingBookmarkTarget, setEditingBookmarkTarget] =
    useState<BookmarkModalTarget | null>(null)
  const [deletingBookmarkTurnId, setDeletingBookmarkTurnId] = useState<string | null>(
    null,
  )
  const [bookmarkActionError, setBookmarkActionError] = useState<string | null>(null)

  const searchParams = new URLSearchParams(location.search)
  const legacyThreadId = searchParams.get('threadId')

  const cachedWorkspace =
    workspaces.find((ws) => ws.workspace_id === workspaceId) ?? null

  const [fetchedResult, setFetchedResult] = useState<{
    workspaceId: string
    workspace: WorkspaceOut | null
    error: string | null
  } | null>(null)
  const [activeTab, setActiveTab] = useState<WorkspaceTab>('threads')

  const shouldFocusPrompt = Boolean(
    (location.state as { focusPrompt?: boolean } | null)?.focusPrompt,
  )
  const focusTrigger = shouldFocusPrompt ? location.key : workspaceId

  useEffect(() => {
    if (!workspaceId || legacyThreadId) return

    let isCancelled = false

    Promise.all([
      workspaceService.getWorkspace(workspaceId),
      fetchWorkspaceThreads(workspaceId),
      fetchWorkspaceBookmarks(workspaceId),
    ])
      .then(([wsData]) => {
        if (!isCancelled) {
          setFetchedResult({
            workspaceId,
            workspace: wsData,
            error: null,
          })
        }
      })
      .catch((error) => {
        if (!isCancelled) {
          setFetchedResult({
            workspaceId,
            workspace: null,
            error: getErrorMessage(error, 'Không thể tải dữ liệu Không gian thẩm định'),
          })
        }
      })

    return () => {
      isCancelled = true
    }
  }, [workspaceId, legacyThreadId, fetchWorkspaceThreads, fetchWorkspaceBookmarks])

  if (!workspaceId) {
    return null
  }

  // Chuyển hướng dự phòng cho link cũ dạng query param ?threadId=...
  if (legacyThreadId) {
    return (
      <Navigate
        to={`/workspaces/${workspaceId}/threads/${encodeURIComponent(legacyThreadId)}`}
        replace
      />
    )
  }

  const isResolvedForCurrent = fetchedResult?.workspaceId === workspaceId
  const workspace =
    (isResolvedForCurrent ? fetchedResult.workspace : null) ?? cachedWorkspace
  const errorMessage = isResolvedForCurrent ? fetchedResult.error : null
  const isLoadingWorkspace = !workspace && !isResolvedForCurrent

  const threads = threadsByWorkspace[workspaceId] ?? []
  const isLoadingThreads = Boolean(loadingThreadsByWorkspace[workspaceId])
  const bookmarks = bookmarksByWorkspace[workspaceId] ?? []
  const isLoadingBookmarks = Boolean(loadingBookmarksByWorkspace[workspaceId])

  const normalizedQuery = bookmarkSearchQuery.trim().toLowerCase()
  const filteredBookmarks = normalizedQuery
    ? bookmarks.filter((bm) => {
        const queryMatch = bm.user_query.toLowerCase().includes(normalizedQuery)
        const answerMatch = (bm.final_answer ?? '')
          .toLowerCase()
          .includes(normalizedQuery)
        const noteMatch = (bm.note ?? '').toLowerCase().includes(normalizedQuery)
        const titleMatch = (bm.thread_title ?? '')
          .toLowerCase()
          .includes(normalizedQuery)
        return queryMatch || answerMatch || noteMatch || titleMatch
      })
    : bookmarks

  if (isLoadingWorkspace && !workspace) {
    return (
      <div className="min-h-full flex items-center justify-center p-8 text-sm text-muted gap-2.5">
        <Loader2 className="w-4 h-4 animate-spin" />
        <span>Đang tải Không gian thẩm định...</span>
      </div>
    )
  }

  if (errorMessage && !workspace) {
    return (
      <div className="min-h-full flex items-center justify-center p-8">
        <div className="max-w-md w-full rounded-2xl border border-red-200 bg-red-50/90 p-5 text-sm text-red-700 space-y-3">
          <div className="flex items-start gap-2.5">
            <AlertCircle className="w-4 h-4 mt-0.5 shrink-0 text-red-600" />
            <span>{errorMessage}</span>
          </div>
          <button
            type="button"
            onClick={() => navigate('/workspaces')}
            className="px-3.5 py-1.5 rounded-lg text-xs font-medium bg-white border border-red-200 text-red-700 hover:bg-red-100 transition-colors cursor-pointer"
          >
            Quay lại màn hình chính
          </button>
        </div>
      </div>
    )
  }

  const workspaceTitle = workspace?.title ?? workspaceId
  const statusBadge = workspace ? getStatusBadgeStyle(workspace.status) : null

  async function handleCreateThread(initialQuery: string) {
    if (!workspaceId) return
    setCreateThreadError(null)
    try {
      await createThreadAndNavigate(workspaceId, initialQuery, (newThread) => {
        navigate(
          `/workspaces/${workspaceId}/threads/${encodeURIComponent(newThread.thread_id)}`,
        )
      })
    } catch (error) {
      setCreateThreadError(
        getErrorMessage(error, 'Không thể khởi tạo cuộc trò chuyện mới'),
      )
      throw error
    }
  }

  function handleOpenEditBookmarkModal(bm: WorkspaceBookmarkOut) {
    setBookmarkActionError(null)
    setEditingBookmarkTarget({
      turnId: bm.turn_id,
      threadId: bm.thread_id,
      userQuery: bm.user_query,
      finalAnswer: bm.final_answer,
      existingNote: bm.note,
      isBookmarked: true,
    })
  }

  async function handleSaveEditedBookmark(note: string | null) {
    if (!workspaceId || !editingBookmarkTarget) return
    setBookmarkActionError(null)
    await saveTurnBookmark(
      workspaceId,
      editingBookmarkTarget.threadId,
      editingBookmarkTarget.turnId,
      { note },
    )
  }

  async function handleRemoveBookmarkFromModal() {
    if (!workspaceId || !editingBookmarkTarget) return
    setBookmarkActionError(null)
    await removeTurnBookmark(
      workspaceId,
      editingBookmarkTarget.threadId,
      editingBookmarkTarget.turnId,
    )
  }

  async function handleQuickDeleteBookmark(bm: WorkspaceBookmarkOut) {
    if (!workspaceId || deletingBookmarkTurnId === bm.turn_id) return
    setDeletingBookmarkTurnId(bm.turn_id)
    setBookmarkActionError(null)
    try {
      await removeTurnBookmark(workspaceId, bm.thread_id, bm.turn_id)
    } catch (error) {
      setBookmarkActionError(
        getErrorMessage(error, 'Không thể xóa mục đánh dấu. Vui lòng thử lại.'),
      )
    } finally {
      setDeletingBookmarkTurnId((curr) => (curr === bm.turn_id ? null : curr))
    }
  }

  return (
    <div className="min-h-full px-4 sm:px-8 py-10 sm:py-14">
      <div className="max-w-3xl mx-auto space-y-7">
        {/* 1. Header Workspace */}
        <header className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3 min-w-0">
            <div className="w-9 h-9 rounded-xl bg-surface border border-line flex items-center justify-center text-brand shrink-0">
              <FolderOpen className="w-5 h-5" />
            </div>
            <h1 className="text-2xl sm:text-3xl font-semibold tracking-tight text-heading truncate">
              {workspaceTitle}
            </h1>
          </div>

          {statusBadge && (
            <span
              className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold border ${statusBadge.className}`}
            >
              {statusBadge.label}
            </span>
          )}
        </header>

        {/* 2. Ô nhập câu hỏi mới */}
        <div className="space-y-2.5">
          {createThreadError && (
            <div
              role="alert"
              className="rounded-xl border border-red-200 bg-red-50/90 px-3.5 py-2.5 text-xs text-red-700 flex items-center justify-between gap-3"
            >
              <div className="flex items-center gap-2 min-w-0">
                <AlertCircle className="w-3.5 h-3.5 text-red-600 shrink-0" />
                <span className="truncate">{createThreadError}</span>
              </div>
              <button
                type="button"
                onClick={() => setCreateThreadError(null)}
                aria-label="Đóng thông báo lỗi"
                className="p-0.5 rounded-md text-red-600 hover:bg-red-100 transition-colors cursor-pointer shrink-0"
              >
                <X className="w-3.5 h-3.5" />
              </button>
            </div>
          )}

          <ChatPromptBox
            placeholder={`Trò chuyện mới trong ${workspaceTitle}`}
            autoFocus
            focusTrigger={focusTrigger ?? workspaceId}
            isSubmitting={isCreatingThread}
            onSubmit={handleCreateThread}
          />
        </div>

        {/* 3. Thanh chuyển đổi 2 Tab (Cuộc trò chuyện | Đánh dấu) */}
        <div className="space-y-3 pt-1">
          <div
            role="tablist"
            aria-label="Chế độ xem trong Workspace"
            className="inline-flex items-center gap-1.5"
          >
            <button
              type="button"
              role="tab"
              aria-selected={activeTab === 'threads'}
              onClick={() => setActiveTab('threads')}
              className={`inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-full text-xs font-medium border transition-colors cursor-pointer ${
                activeTab === 'threads'
                  ? 'bg-platinum/90 text-heading border-line font-semibold'
                  : 'bg-transparent text-muted border-transparent hover:text-heading hover:bg-surface'
              }`}
            >
              <span>Cuộc trò chuyện</span>
              {threads.length > 0 && (
                <span className="text-[11px] opacity-75">({threads.length})</span>
              )}
            </button>

            <button
              type="button"
              role="tab"
              aria-selected={activeTab === 'bookmarks'}
              onClick={() => setActiveTab('bookmarks')}
              className={`inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-full text-xs font-medium border transition-colors cursor-pointer ${
                activeTab === 'bookmarks'
                  ? 'bg-platinum/90 text-heading border-line font-semibold'
                  : 'bg-transparent text-muted border-transparent hover:text-heading hover:bg-surface'
              }`}
            >
              <span>Đánh dấu</span>
              {bookmarks.length > 0 && (
                <span className="text-[11px] opacity-75">({bookmarks.length})</span>
              )}
            </button>
          </div>

          {/* 4. Nội dung từng Tab */}
          {activeTab === 'threads' ? (
            <section aria-label="Danh sách cuộc trò chuyện">
              {isLoadingThreads && threads.length === 0 ? (
                <div className="py-10 flex items-center justify-center gap-2 text-xs text-muted">
                  <Loader2 className="w-4 h-4 animate-spin" />
                  <span>Đang tải danh sách cuộc trò chuyện...</span>
                </div>
              ) : threads.length === 0 ? (
                <div className="rounded-2xl border border-dashed border-line bg-surface/50 px-6 py-10 text-center text-sm text-muted">
                  Chưa có cuộc trò chuyện nào trong không gian này. Hãy nhập câu hỏi ở ô phía trên
                  để bắt đầu.
                </div>
              ) : (
                <ul className="divide-y divide-line/60 border-t border-line/60">
                  {threads.map((thread) => (
                    <li key={thread.thread_id}>
                      <button
                        type="button"
                        onClick={() =>
                          navigate(
                            `/workspaces/${workspaceId}/threads/${encodeURIComponent(
                              thread.thread_id,
                            )}`,
                          )
                        }
                        className="w-full py-3.5 px-2 flex items-center justify-between gap-4 text-left hover:bg-surface/80 rounded-lg transition-colors cursor-pointer group"
                      >
                        <div className="min-w-0 flex items-center gap-2.5">
                          <MessageSquare className="w-4 h-4 text-muted group-hover:text-heading shrink-0 transition-colors" />
                          <span className="text-sm font-medium text-heading truncate">
                            {thread.title || 'Cuộc trò chuyện không tiêu đề'}
                          </span>
                        </div>

                        <span className="text-xs text-muted shrink-0">
                          {formatShortDate(thread.updated_at)}
                        </span>
                      </button>
                    </li>
                  ))}
                </ul>
              )}
            </section>
          ) : (
            <section aria-label="Danh sách đánh dấu" className="space-y-3">
              {bookmarkActionError && (
                <div
                  role="alert"
                  className="rounded-xl border border-red-200 bg-red-50/90 px-3.5 py-2 text-xs text-red-700 flex items-center justify-between gap-3"
                >
                  <div className="flex items-center gap-2 min-w-0">
                    <AlertCircle className="w-3.5 h-3.5 text-red-600 shrink-0" />
                    <span className="truncate">{bookmarkActionError}</span>
                  </div>
                  <button
                    type="button"
                    onClick={() => setBookmarkActionError(null)}
                    aria-label="Đóng thông báo lỗi"
                    className="p-0.5 rounded-md text-red-600 hover:bg-red-100 transition-colors cursor-pointer shrink-0"
                  >
                    <X className="w-3.5 h-3.5" />
                  </button>
                </div>
              )}

              {bookmarks.length > 0 && (
                <div className="relative">
                  <Search className="w-4 h-4 text-muted absolute left-3.5 top-1/2 -translate-y-1/2 pointer-events-none" />
                  <input
                    type="search"
                    value={bookmarkSearchQuery}
                    onChange={(ev) => setBookmarkSearchQuery(ev.target.value)}
                    placeholder="Tìm kiếm trong mục đã đánh dấu (câu hỏi, nội dung trả lời, ghi chú)..."
                    className="w-full rounded-xl border border-line bg-surface-elevated pl-9 pr-8 py-2 text-xs sm:text-sm text-heading placeholder:text-muted focus:outline-none focus:ring-2 focus:ring-accent/45 focus:border-accent transition-all"
                  />
                  {bookmarkSearchQuery && (
                    <button
                      type="button"
                      onClick={() => setBookmarkSearchQuery('')}
                      aria-label="Xóa từ khóa tìm kiếm"
                      className="p-1 rounded-md text-muted hover:text-heading absolute right-2.5 top-1/2 -translate-y-1/2 cursor-pointer"
                    >
                      <X className="w-3.5 h-3.5" />
                    </button>
                  )}
                </div>
              )}

              {isLoadingBookmarks && bookmarks.length === 0 ? (
                <div className="py-10 flex items-center justify-center gap-2 text-xs text-muted">
                  <Loader2 className="w-4 h-4 animate-spin" />
                  <span>Đang tải danh sách đánh dấu...</span>
                </div>
              ) : bookmarks.length === 0 ? (
                <div className="rounded-2xl border border-dashed border-line bg-surface/50 px-6 py-10 text-center text-sm text-muted">
                  Chưa có mục đánh dấu nào trong không gian này.
                </div>
              ) : filteredBookmarks.length === 0 ? (
                <div className="rounded-2xl border border-dashed border-line bg-surface/50 px-6 py-10 text-center text-sm text-muted">
                  Không tìm thấy mục đánh dấu nào khớp với từ khóa &ldquo;{bookmarkSearchQuery}&rdquo;.
                </div>
              ) : (
                <ul className="space-y-3 pt-1">
                  {filteredBookmarks.map((bm) => {
                    const isDeleting = deletingBookmarkTurnId === bm.turn_id
                    return (
                      <li
                        key={bm.bookmark_id}
                        className="rounded-2xl border border-line bg-surface-elevated p-4 hover:border-brand/40 transition-colors space-y-3"
                      >
                        <div className="flex items-center justify-between gap-3 text-xs text-muted">
                          <span className="inline-flex items-center gap-1.5 font-medium text-body truncate">
                            <Bookmark className="w-3.5 h-3.5 text-accent shrink-0" />
                            <span className="truncate">
                              {bm.thread_title || 'Cuộc trò chuyện không tiêu đề'}
                            </span>
                          </span>
                          <span className="shrink-0">{formatShortDate(bm.created_at)}</span>
                        </div>

                        <div className="space-y-1">
                          <p className="text-sm font-semibold text-heading line-clamp-2">
                            {bm.user_query}
                          </p>
                          {bm.final_answer && (
                            <p className="text-xs text-body leading-relaxed line-clamp-3">
                              {bm.final_answer}
                            </p>
                          )}
                        </div>

                        {bm.note && (
                          <div className="flex items-start gap-1.5 rounded-lg bg-earth-soft border border-earth-sand px-3 py-2 text-xs text-heading">
                            <StickyNote className="w-3.5 h-3.5 mt-0.5 text-accent shrink-0" />
                            <span className="whitespace-pre-wrap break-words">{bm.note}</span>
                          </div>
                        )}

                        <div className="flex flex-wrap items-center justify-between gap-2 pt-2 border-t border-line/60">
                          <button
                            type="button"
                            onClick={() =>
                              navigate(
                                `/workspaces/${workspaceId}/threads/${encodeURIComponent(
                                  bm.thread_id,
                                )}?turnId=${encodeURIComponent(bm.turn_id)}`,
                              )
                            }
                            className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg text-xs font-medium bg-surface border border-line text-heading hover:bg-platinum/70 transition-colors cursor-pointer"
                          >
                            <ArrowUpRight className="w-3.5 h-3.5 text-accent" />
                            <span>Mở trong cuộc trò chuyện</span>
                          </button>

                          <div className="flex items-center gap-1.5">
                            <button
                              type="button"
                              onClick={() => handleOpenEditBookmarkModal(bm)}
                              disabled={isDeleting}
                              className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg text-xs font-medium bg-surface border border-line text-body hover:text-heading hover:bg-platinum/70 transition-colors cursor-pointer disabled:opacity-50"
                            >
                              <Pencil className="w-3 h-3" />
                              <span>Sửa ghi chú</span>
                            </button>

                            <button
                              type="button"
                              onClick={() => void handleQuickDeleteBookmark(bm)}
                              disabled={isDeleting}
                              className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg text-xs font-medium border border-red-200 bg-red-50/70 text-red-700 hover:bg-red-100 transition-colors cursor-pointer disabled:opacity-50"
                            >
                              {isDeleting ? (
                                <Loader2 className="w-3 h-3 animate-spin" />
                              ) : (
                                <Trash2 className="w-3 h-3" />
                              )}
                              <span>Xóa đánh dấu</span>
                            </button>
                          </div>
                        </div>
                      </li>
                    )
                  })}
                </ul>
              )}
            </section>
          )}
        </div>
      </div>

      {/* Modal sửa ghi chú đánh dấu ngay tại màn hình Workspace Overview */}
      <BookmarkModal
        isOpen={editingBookmarkTarget !== null}
        target={editingBookmarkTarget}
        onClose={() => setEditingBookmarkTarget(null)}
        onSave={handleSaveEditedBookmark}
        onRemove={handleRemoveBookmarkFromModal}
      />
    </div>
  )
}
