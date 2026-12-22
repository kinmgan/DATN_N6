import type {
  ThreadOut,
  WorkspaceBookmarkOut,
  WorkspaceOut,
  WorkspaceStatus,
} from '@shared/index'
import {
  AlertCircle,
  Check,
  Loader2,
  Pencil,
  Search,
  Trash2,
  X,
} from 'lucide-react'
import { type KeyboardEvent, useEffect, useState } from 'react'
import { Navigate, useLocation, useNavigate, useParams } from 'react-router'
import {
  BookmarkModal,
  type BookmarkModalTarget,
} from '@/components/conversation/BookmarkModal'
import { ChatPromptBox } from '@/components/workspace/ChatPromptBox'
import { DirectExternalQueryTab } from '@/components/workspace/DirectExternalQueryTab'
import { WorkspaceDocumentsTab } from '@/components/workspace/WorkspaceDocumentsTab'
import {
  type SidePanelTarget,
  WorkspaceSidePanel,
} from '@/components/workspace/WorkspaceSidePanel'
import { getErrorMessage } from '@/lib/api-client'
import { workspaceService } from '@/services/workspace.service'
import { useConversationStore } from '@/stores/conversation.store'
import { useWorkspaceStore } from '@/stores/workspace.store'

type WorkspaceTab = 'threads' | 'bookmarks' | 'documents' | 'external'

function formatShortDate(isoDate: string): string {
  const date = new Date(isoDate)
  if (Number.isNaN(date.getTime())) {
    return ''
  }
  const day = date.getDate()
  const month = date.getMonth() + 1
  return `${day} thg ${month}`
}

function formatWorkspaceDisplayTitle(rawTitle: string): string {
  const cleaned = rawTitle.replace(/^Thẩm\s+định\s+/i, '').trim()
  return cleaned || rawTitle
}

/** Loại bỏ ký tự Markdown thô (###, **, *, `) để đoạn trích câu trả lời đọc sạch mắt. */
function stripMarkdownPreview(raw: string): string {
  return raw
    .replace(/^#{1,6}\s+/gm, '')
    .replace(/\*\*(.*?)\*\*/g, '$1')
    .replace(/\*(.*?)\*/g, '$1')
    .replace(/`([^`]+)`/g, '$1')
    .replace(/^\s*[-*•]\s+/gm, '')
    .replace(/\s+/g, ' ')
    .trim()
}

function getStatusNotice(status: WorkspaceStatus): {
  label: string
  className: string
} | null {
  switch (status) {
    case 'READY':
      return null
    case 'CREATED':
      return {
        label: 'Đang khởi tạo',
        className: 'bg-surface text-muted border-line',
      }
    case 'CLOSED':
      return {
        label: 'Đã đóng',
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
    totalThreadsByWorkspace,
    hasMoreThreadsByWorkspace,
    loadingThreadsByWorkspace,
    loadingMoreThreadsByWorkspace,
    bookmarksByWorkspace,
    totalBookmarksByWorkspace,
    hasMoreBookmarksByWorkspace,
    loadingBookmarksByWorkspace,
    loadingMoreBookmarksByWorkspace,
    fetchWorkspaceThreads,
    loadMoreWorkspaceThreads,
    fetchWorkspaceBookmarks,
    loadMoreWorkspaceBookmarks,
  } = useWorkspaceStore()

  const {
    isCreatingThread,
    createThreadAndNavigate,
    renameThread,
    saveTurnBookmark,
    removeTurnBookmark,
  } = useConversationStore()

  const [createThreadError, setCreateThreadError] = useState<string | null>(null)
  const [threadSearchQuery, setThreadSearchQuery] = useState('')
  const [editingThreadId, setEditingThreadId] = useState<string | null>(null)
  const [draftThreadTitle, setDraftThreadTitle] = useState('')
  const [savingThreadId, setSavingThreadId] = useState<string | null>(null)
  const [threadActionError, setThreadActionError] = useState<string | null>(null)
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
  const [sidePanelTarget, setSidePanelTarget] = useState<SidePanelTarget | null>(null)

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
  const totalThreads = totalThreadsByWorkspace[workspaceId] ?? threads.length
  const hasMoreThreads = Boolean(hasMoreThreadsByWorkspace[workspaceId])
  const isLoadingThreads = Boolean(loadingThreadsByWorkspace[workspaceId])
  const isLoadingMoreThreads = Boolean(loadingMoreThreadsByWorkspace[workspaceId])
  const bookmarks = bookmarksByWorkspace[workspaceId] ?? []
  const totalBookmarks = totalBookmarksByWorkspace[workspaceId] ?? bookmarks.length
  const hasMoreBookmarks = Boolean(hasMoreBookmarksByWorkspace[workspaceId])
  const isLoadingBookmarks = Boolean(loadingBookmarksByWorkspace[workspaceId])
  const isLoadingMoreBookmarks = Boolean(loadingMoreBookmarksByWorkspace[workspaceId])

  const normalizedThreadQuery = threadSearchQuery.trim().toLowerCase()
  const filteredThreads = normalizedThreadQuery
    ? threads.filter((thread) =>
        (thread.title ?? 'Cuộc trò chuyện không tiêu đề')
          .toLowerCase()
          .includes(normalizedThreadQuery),
      )
    : threads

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
            className="px-3.5 py-1.5 rounded-lg text-xs font-medium bg-surface-elevated border border-red-200 text-red-700 hover:bg-red-100 transition-colors cursor-pointer"
          >
            Quay lại màn hình chính
          </button>
        </div>
      </div>
    )
  }

  const workspaceTitle = formatWorkspaceDisplayTitle(workspace?.title ?? workspaceId)
  const statusNotice = workspace ? getStatusNotice(workspace.status) : null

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

  function handleStartEditThread(thread: ThreadOut) {
    setThreadActionError(null)
    setEditingThreadId(thread.thread_id)
    setDraftThreadTitle(thread.title || '')
  }

  function handleCancelEditThread() {
    if (savingThreadId) return
    setEditingThreadId(null)
    setDraftThreadTitle('')
  }

  async function handleSaveThreadTitle(thread: ThreadOut) {
    if (!workspaceId || savingThreadId) return
    const cleaned = draftThreadTitle.trim()
    if (!cleaned || cleaned === (thread.title ?? '').trim()) {
      setEditingThreadId(null)
      return
    }

    setSavingThreadId(thread.thread_id)
    setThreadActionError(null)
    try {
      await renameThread(workspaceId, thread.thread_id, cleaned)
      setEditingThreadId(null)
    } catch (error) {
      setThreadActionError(
        getErrorMessage(error, 'Không thể đổi tên cuộc trò chuyện. Vui lòng thử lại.'),
      )
    } finally {
      setSavingThreadId(null)
    }
  }

  function handleThreadInputKeyDown(
    event: KeyboardEvent<HTMLInputElement>,
    thread: ThreadOut,
  ) {
    if (event.key === 'Enter') {
      event.preventDefault()
      void handleSaveThreadTitle(thread)
    } else if (event.key === 'Escape') {
      event.preventDefault()
      handleCancelEditThread()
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
    <div className="relative flex h-full overflow-hidden print:block print:h-auto print:overflow-visible">
    <div className="min-w-0 flex-1 overflow-y-auto px-4 sm:px-8 py-10 sm:py-14 print:overflow-visible">
      <div className="max-w-3xl mx-auto space-y-9">
        {/* 1. Header Workspace */}
        <header className="flex flex-wrap items-center gap-3">
          <h1 className="text-2xl sm:text-[28px] font-semibold tracking-tight text-heading">
            {workspaceTitle}
          </h1>
          {statusNotice && (
            <span
              className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium border ${statusNotice.className}`}
            >
              {statusNotice.label}
            </span>
          )}
        </header>

        {/* 2. Ô nhập câu hỏi mới */}
        <div className="space-y-2.5 pt-1">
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

        {/* 3. Thanh chuyển đổi Tab */}
        <div className="space-y-5 pt-2">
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
              {totalThreads > 0 && (
                <span className="text-[11px] opacity-75">({totalThreads})</span>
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
              {totalBookmarks > 0 && (
                <span className="text-[11px] opacity-75">({totalBookmarks})</span>
              )}
            </button>

            <button
              type="button"
              role="tab"
              aria-selected={activeTab === 'documents'}
              onClick={() => setActiveTab('documents')}
              className={`inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-full text-xs font-medium border transition-colors cursor-pointer ${
                activeTab === 'documents'
                  ? 'bg-platinum/90 text-heading border-line font-semibold'
                  : 'bg-transparent text-muted border-transparent hover:text-heading hover:bg-surface'
              }`}
            >
              <span>Tài liệu DMS</span>
            </button>

            <button
              type="button"
              role="tab"
              aria-selected={activeTab === 'external'}
              onClick={() => setActiveTab('external')}
              className={`inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-full text-xs font-medium border transition-colors cursor-pointer ${
                activeTab === 'external'
                  ? 'bg-platinum/90 text-heading border-line font-semibold'
                  : 'bg-transparent text-muted border-transparent hover:text-heading hover:bg-surface'
              }`}
            >
              <span>CIC & T24</span>
            </button>
          </div>

          {/* 4. Nội dung từng Tab */}
          {activeTab === 'documents' ? (
            <section aria-label="Tài liệu và tra cứu DMS" className="h-[640px] overflow-hidden rounded-2xl border border-line bg-surface-elevated">
              <WorkspaceDocumentsTab
                key={workspaceId}
                workspaceId={workspaceId}
                onInspectDocument={(payload) =>
                  setSidePanelTarget({ kind: 'DOCUMENT_CHUNK', ...payload })
                }
              />
            </section>
          ) : activeTab === 'external' ? (
            <section aria-label="Tra cứu CIC và T24" className="h-[640px] overflow-hidden rounded-2xl border border-line bg-surface-elevated">
              <DirectExternalQueryTab key={workspaceId} workspaceId={workspaceId} />
            </section>
          ) : activeTab === 'threads' ? (
            <section aria-label="Danh sách cuộc trò chuyện" className="space-y-4">
              {threadActionError && (
                <div
                  role="alert"
                  className="rounded-xl border border-red-200 bg-red-50/90 px-3.5 py-2 text-xs text-red-700 flex items-center justify-between gap-3"
                >
                  <div className="flex items-center gap-2 min-w-0">
                    <AlertCircle className="w-3.5 h-3.5 text-red-600 shrink-0" />
                    <span className="truncate">{threadActionError}</span>
                  </div>
                  <button
                    type="button"
                    onClick={() => setThreadActionError(null)}
                    aria-label="Đóng thông báo lỗi"
                    className="p-0.5 rounded-md text-red-600 hover:bg-red-100 transition-colors cursor-pointer shrink-0"
                  >
                    <X className="w-3.5 h-3.5" />
                  </button>
                </div>
              )}

              {threads.length > 0 && (
                <div className="relative">
                  <Search className="w-4 h-4 text-muted absolute left-3.5 top-1/2 -translate-y-1/2 pointer-events-none" />
                  <input
                    type="search"
                    value={threadSearchQuery}
                    onChange={(ev) => setThreadSearchQuery(ev.target.value)}
                    placeholder="Tìm kiếm cuộc trò chuyện theo tiêu đề..."
                    className="w-full rounded-xl border border-line bg-surface-elevated pl-9 pr-8 py-2.5 text-xs sm:text-sm text-heading placeholder:text-muted focus:outline-none focus:ring-2 focus:ring-accent/45 focus:border-accent transition-all"
                  />
                  {threadSearchQuery && (
                    <button
                      type="button"
                      onClick={() => setThreadSearchQuery('')}
                      aria-label="Xóa từ khóa tìm kiếm cuộc trò chuyện"
                      className="p-1 rounded-md text-muted hover:text-heading absolute right-2.5 top-1/2 -translate-y-1/2 cursor-pointer"
                    >
                      <X className="w-3.5 h-3.5" />
                    </button>
                  )}
                </div>
              )}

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
              ) : filteredThreads.length === 0 ? (
                <div className="rounded-2xl border border-dashed border-line bg-surface/50 px-6 py-10 text-center text-sm text-muted">
                  Không tìm thấy cuộc trò chuyện nào khớp với từ khóa &ldquo;{threadSearchQuery}&rdquo;.
                </div>
              ) : (
                <ul className="divide-y divide-line/50 pt-1">
                  {filteredThreads.map((thread) => {
                    const isEditingThis = editingThreadId === thread.thread_id
                    const isSavingThis = savingThreadId === thread.thread_id

                    return (
                      <li key={thread.thread_id}>
                        {isEditingThis ? (
                          <div className="py-3.5 px-3 flex items-center gap-2">
                            <input
                              type="text"
                              autoFocus
                              value={draftThreadTitle}
                              disabled={isSavingThis}
                              maxLength={500}
                              onChange={(ev) => setDraftThreadTitle(ev.target.value)}
                              onKeyDown={(ev) => handleThreadInputKeyDown(ev, thread)}
                              aria-label="Tiêu đề cuộc trò chuyện"
                              placeholder="Nhập tiêu đề cuộc trò chuyện..."
                              className="flex-1 min-w-0 rounded-lg border border-accent bg-surface px-3 py-1.5 text-sm font-medium text-heading focus:outline-none focus:ring-2 focus:ring-accent/40 disabled:opacity-60"
                            />
                            <button
                              type="button"
                              onClick={() => void handleSaveThreadTitle(thread)}
                              disabled={isSavingThis || !draftThreadTitle.trim()}
                              title="Lưu tiêu đề (Enter)"
                              aria-label="Lưu tiêu đề"
                              className="p-1.5 rounded-lg bg-brand text-brand-foreground hover:bg-brand-hover disabled:opacity-50 transition-colors cursor-pointer shrink-0"
                            >
                              {isSavingThis ? (
                                <Loader2 className="w-3.5 h-3.5 animate-spin" />
                              ) : (
                                <Check className="w-3.5 h-3.5" />
                              )}
                            </button>
                            <button
                              type="button"
                              onClick={handleCancelEditThread}
                              disabled={isSavingThis}
                              title="Hủy (Esc)"
                              aria-label="Hủy đổi tên"
                              className="p-1.5 rounded-lg border border-line bg-surface text-muted hover:text-heading hover:bg-platinum/70 disabled:opacity-50 transition-colors cursor-pointer shrink-0"
                            >
                              <X className="w-3.5 h-3.5" />
                            </button>
                          </div>
                        ) : (
                          <div className="w-full py-4 px-3 flex items-center justify-between gap-4 hover:bg-surface/75 rounded-xl transition-colors group">
                            <button
                              type="button"
                              onClick={() =>
                                navigate(
                                  `/workspaces/${workspaceId}/threads/${encodeURIComponent(
                                    thread.thread_id,
                                  )}`,
                                )
                              }
                              className="min-w-0 flex-1 text-left cursor-pointer"
                            >
                              <span className="block text-[15px] font-medium leading-snug text-heading truncate">
                                {thread.title || 'Cuộc trò chuyện không tiêu đề'}
                              </span>
                            </button>

                            <div className="flex items-center gap-2.5 shrink-0">
                              <button
                                type="button"
                                onClick={() => handleStartEditThread(thread)}
                                title="Đổi tên cuộc trò chuyện"
                                aria-label="Đổi tên cuộc trò chuyện"
                                className="opacity-0 group-hover:opacity-100 focus:opacity-100 p-1.5 rounded-md text-muted hover:text-heading hover:bg-platinum/70 transition-all cursor-pointer"
                              >
                                <Pencil className="w-3.5 h-3.5" />
                              </button>
                              <span className="text-xs text-muted/80 tabular-nums">
                                {formatShortDate(thread.updated_at)}
                              </span>
                            </div>
                          </div>
                        )}
                      </li>
                    )
                  })}
                </ul>
              )}

              {hasMoreThreads && (
                <div className="pt-2 flex justify-center">
                  <button
                    type="button"
                    disabled={isLoadingMoreThreads}
                    onClick={() =>
                      void loadMoreWorkspaceThreads(workspaceId).catch((error) => {
                        setThreadActionError(
                          getErrorMessage(
                            error,
                            'Không thể tải thêm danh sách cuộc trò chuyện.',
                          ),
                        )
                      })
                    }
                    className="inline-flex items-center gap-2 rounded-xl border border-line bg-surface-elevated px-4 py-2 text-xs font-medium text-heading hover:bg-platinum/70 disabled:opacity-50 transition-colors cursor-pointer"
                  >
                    {isLoadingMoreThreads && (
                      <Loader2 className="w-3.5 h-3.5 animate-spin" />
                    )}
                    <span>
                      Tải thêm cuộc trò chuyện ({threads.length}/{totalThreads})
                    </span>
                  </button>
                </div>
              )}
            </section>
          ) : (
            <section aria-label="Danh sách đánh dấu" className="space-y-4">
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
                    placeholder="Tìm kiếm trong mục đã đánh dấu..."
                    className="w-full rounded-xl border border-line bg-surface-elevated pl-9 pr-8 py-2.5 text-xs sm:text-sm text-heading placeholder:text-muted focus:outline-none focus:ring-2 focus:ring-accent/45 focus:border-accent transition-all"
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
                <ul className="divide-y divide-line/50 pt-1">
                  {filteredBookmarks.map((bm) => {
                    const isDeleting = deletingBookmarkTurnId === bm.turn_id
                    const cleanAnswer = bm.final_answer
                      ? stripMarkdownPreview(bm.final_answer)
                      : null
                    const threadTitle = bm.thread_title?.trim() ?? ''
                    const showThreadTitle =
                      Boolean(threadTitle) &&
                      !bm.user_query.trim().toLowerCase().startsWith(threadTitle.toLowerCase())

                    return (
                      <li
                        key={bm.bookmark_id}
                        className="group py-5 px-3 -mx-3 rounded-xl hover:bg-surface/65 transition-colors space-y-2.5"
                      >
                        <div className="flex items-start justify-between gap-4">
                          <button
                            type="button"
                            onClick={() =>
                              navigate(
                                `/workspaces/${workspaceId}/threads/${encodeURIComponent(
                                  bm.thread_id,
                                )}?turnId=${encodeURIComponent(bm.turn_id)}`,
                              )
                            }
                            className="min-w-0 flex-1 text-left space-y-1.5 cursor-pointer"
                          >
                            {showThreadTitle && (
                              <p className="text-xs text-muted/80 truncate">{threadTitle}</p>
                            )}
                            <p className="text-[15px] font-semibold leading-snug text-heading line-clamp-2 group-hover:text-brand transition-colors">
                              {bm.user_query}
                            </p>
                            {cleanAnswer && (
                              <p className="text-[13.5px] text-muted leading-relaxed line-clamp-2">
                                {cleanAnswer}
                              </p>
                            )}
                          </button>

                          <div className="flex items-center gap-1.5 shrink-0 pt-0.5">
                            <button
                              type="button"
                              onClick={() => handleOpenEditBookmarkModal(bm)}
                              disabled={isDeleting}
                              title="Sửa ghi chú"
                              aria-label="Sửa ghi chú"
                              className="opacity-0 group-hover:opacity-100 focus:opacity-100 p-1.5 rounded-md text-muted hover:text-heading hover:bg-platinum/70 transition-all cursor-pointer disabled:opacity-50"
                            >
                              <Pencil className="w-3.5 h-3.5" />
                            </button>
                            <button
                              type="button"
                              onClick={() => void handleQuickDeleteBookmark(bm)}
                              disabled={isDeleting}
                              title="Xóa đánh dấu"
                              aria-label="Xóa đánh dấu"
                              className="opacity-0 group-hover:opacity-100 focus:opacity-100 p-1.5 rounded-md text-muted hover:text-red-600 hover:bg-red-50 transition-all cursor-pointer disabled:opacity-50"
                            >
                              {isDeleting ? (
                                <Loader2 className="w-3.5 h-3.5 animate-spin" />
                              ) : (
                                <Trash2 className="w-3.5 h-3.5" />
                              )}
                            </button>
                            <span className="text-xs text-muted/80 tabular-nums pl-1">
                              {formatShortDate(bm.created_at)}
                            </span>
                          </div>
                        </div>

                        {bm.note && (
                          <p className="border-l-2 border-brand/35 pl-3 py-0.5 text-xs text-body leading-relaxed whitespace-pre-wrap break-words">
                            <span className="font-medium text-muted mr-1.5">Ghi chú:</span>
                            {bm.note}
                          </p>
                        )}
                      </li>
                    )
                  })}
                </ul>
              )}

              {hasMoreBookmarks && (
                <div className="pt-2 flex justify-center">
                  <button
                    type="button"
                    disabled={isLoadingMoreBookmarks}
                    onClick={() =>
                      void loadMoreWorkspaceBookmarks(workspaceId).catch((error) => {
                        setBookmarkActionError(
                          getErrorMessage(
                            error,
                            'Không thể tải thêm danh sách đánh dấu.',
                          ),
                        )
                      })
                    }
                    className="inline-flex items-center gap-2 rounded-xl border border-line bg-surface-elevated px-4 py-2 text-xs font-medium text-heading hover:bg-platinum/70 disabled:opacity-50 transition-colors cursor-pointer"
                  >
                    {isLoadingMoreBookmarks && (
                      <Loader2 className="w-3.5 h-3.5 animate-spin" />
                    )}
                    <span>
                      Tải thêm đánh dấu ({bookmarks.length}/{totalBookmarks})
                    </span>
                  </button>
                </div>
              )}
            </section>
          )}
        </div>
      </div>

      {/* Modal sửa ghi chú đánh dấu ngay tại màn hình Workspace */}
      <BookmarkModal
        isOpen={editingBookmarkTarget !== null}
        target={editingBookmarkTarget}
        onClose={() => setEditingBookmarkTarget(null)}
        onSave={handleSaveEditedBookmark}
        onRemove={handleRemoveBookmarkFromModal}
      />
    </div>

    {sidePanelTarget && (
      <WorkspaceSidePanel
        workspaceId={workspaceId}
        target={sidePanelTarget}
        onClose={() => setSidePanelTarget(null)}
        onBackToSearch={() => setSidePanelTarget(null)}
      />
    )}
    </div>
  )
}
