import type { EnrichedCitationOut, FeedbackReason, TurnOut } from '@shared/index'
import { AlertCircle, Loader2, RefreshCw, X } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { useLocation, useNavigate, useParams, useSearchParams } from 'react-router'
import type {
  AppraisalRestoreState,
  ThreadNavigationState,
} from '@/components/appraisal/askWidgetUtils'
import {
  BookmarkModal,
  type BookmarkModalTarget,
} from '@/components/conversation/BookmarkModal'
import {
  FeedbackModal,
  type FeedbackModalTarget,
} from '@/components/conversation/FeedbackModal'
import { ThreadHeader } from '@/components/conversation/ThreadHeader'
import { TurnMessageList } from '@/components/conversation/TurnMessageList'
import { citationToSidePanelTarget } from '@/components/investigation/citationUtils'
import { ChatPromptBox } from '@/components/workspace/ChatPromptBox'
import {
  type SidePanelTarget,
  WorkspaceSidePanel,
} from '@/components/workspace/WorkspaceSidePanel'
import { getErrorMessage } from '@/lib/api-client'
import { useAuthStore } from '@/stores/auth.store'
import { useConversationStore } from '@/stores/conversation.store'
import { useWorkspaceStore } from '@/stores/workspace.store'

export default function ThreadDetailPage() {
  const { workspaceId, threadId } = useParams<{
    workspaceId: string
    threadId: string
  }>()
  const navigate = useNavigate()
  const location = useLocation()
  const [searchParams] = useSearchParams()
  const targetTurnIdFromQuery = searchParams.get('turnId')
  const navState = (location.state as ThreadNavigationState | null) ?? null
  const returnTo = navState?.returnTo ?? null

  const user = useAuthStore((state) => state.user)
  const { workspaces, threadsByWorkspace, fetchWorkspaceThreads } = useWorkspaceStore()
  const {
    currentThread,
    isLoadingThread,
    isSendingTurn,
    threadError,
    sendTurnError,
    pendingQuery,
    streamingPhase,
    statusMessage,
    streamingContent,
    activeIntent,
    activeRunId,
    activeToolName,
    stepsLog,
    loadThread,
    renameThread,
    sendMessage,
    resumeTurn,
    cancelActiveTurn,
    saveTurnBookmark,
    removeTurnBookmark,
    submitTurnFeedback,
    removeTurnFeedback,
    clearSendTurnError,
    leaveCurrentThread,
  } = useConversationStore()

  const [bookmarkModalTarget, setBookmarkModalTarget] =
    useState<BookmarkModalTarget | null>(null)
  const [feedbackModalTarget, setFeedbackModalTarget] =
    useState<FeedbackModalTarget | null>(null)
  const [highlightedTurnId, setHighlightedTurnId] = useState<string | null>(null)
  const [actionError, setActionError] = useState<string | null>(null)
  const [sidePanelState, setSidePanelState] = useState<{
    isOpen: boolean
    target: SidePanelTarget | null
  }>(() =>
    navState?.initialSidePanelTarget
      ? { isOpen: true, target: navState.initialSidePanelTarget }
      : { isOpen: false, target: null },
  )

  useEffect(() => {
    if (!navState?.initialSidePanelTarget) return
    setSidePanelState({ isOpen: true, target: navState.initialSidePanelTarget })
  }, [navState?.initialSidePanelTarget])

  // Phím tắt Ctrl+K / Cmd+K: bật/tắt Split Side Panel (chế độ tra cứu)
  useEffect(() => {
    function onKeyDown(event: KeyboardEvent) {
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'k') {
        event.preventDefault()
        setSidePanelState((s) => ({ isOpen: !s.isOpen, target: null }))
      }
    }
    window.addEventListener('keydown', onKeyDown)
    return () => window.removeEventListener('keydown', onKeyDown)
  }, [])

  // Tải chi tiết Thread và đồng bộ danh sách Threads ở Sidebar khi vào thẳng bằng URL (F5 / Deep-link)
  useEffect(() => {
    if (!workspaceId || !threadId) return

    void loadThread(workspaceId, threadId).catch(() => {
      // Lỗi đã được lưu vào threadError trong store
    })

    const existingThreads = useWorkspaceStore.getState().threadsByWorkspace[workspaceId]
    const isLoadingWsThreads =
      useWorkspaceStore.getState().loadingThreadsByWorkspace[workspaceId]
    if (!existingThreads && !isLoadingWsThreads) {
      void fetchWorkspaceThreads(workspaceId).catch(() => {
        // Bỏ qua lỗi phụ ở Sidebar
      })
    }
  }, [workspaceId, threadId, loadThread, fetchWorkspaceThreads])

  const isCurrentMatched =
    currentThread !== null &&
    currentThread.workspace_id === workspaceId &&
    currentThread.thread_id === threadId

  const activeThread = isCurrentMatched ? currentThread : null

  // Kích hoạt cuộn & highlight lượt hỏi đáp khi điều hướng từ Tab Đánh dấu (?turnId=...)
  useEffect(() => {
    if (!targetTurnIdFromQuery || !activeThread) return
    const exists = activeThread.turns.some(
      (turn) => turn.turn_id === targetTurnIdFromQuery,
    )
    if (!exists) return

    setHighlightedTurnId(targetTurnIdFromQuery)
    const timer = window.setTimeout(() => {
      setHighlightedTurnId((curr) =>
        curr === targetTurnIdFromQuery ? null : curr,
      )
    }, 4500)

    return () => window.clearTimeout(timer)
  }, [targetTurnIdFromQuery, activeThread])

  // Lượt AI chạy nền ở backend: khi quay lại trang mà lượt còn PROCESSING (không còn stream SSE),
  // thăm dò định kỳ cho tới khi xong. Dừng sau 10 phút để không lặp vô hạn với lượt mồ côi.
  const hasProcessingTurn =
    activeThread?.turns.some(
      (turn) => turn.status === 'PROCESSING' || turn.status === 'RECEIVED',
    ) ?? false
  useEffect(() => {
    if (!workspaceId || !threadId || !hasProcessingTurn || isSendingTurn) return
    const startedAt = Date.now()
    const timer = window.setInterval(() => {
      if (Date.now() - startedAt > 10 * 60 * 1000) {
        window.clearInterval(timer)
        return
      }
      void loadThread(workspaceId, threadId).catch(() => {
        // Lỗi tạm thời: thử lại ở lần thăm dò sau
      })
    }, 3000)
    return () => window.clearInterval(timer)
  }, [workspaceId, threadId, hasProcessingTurn, isSendingTurn, loadThread])

  const isMountedRef = useRef(false)

  // Dọn view Thread hiện tại khi rời khỏi màn hình hội thoại, KHÔNG hủy các kết nối SSE đang chạy ngầm
  // (Tránh việc React StrictMode chạy mount -> cleanup -> remount, đồng thời giữ luồng SSE sống khi đổi trang).
  useEffect(() => {
    isMountedRef.current = true
    return () => {
      isMountedRef.current = false
      queueMicrotask(() => {
        if (!isMountedRef.current) {
          leaveCurrentThread()
        }
      })
    }
  }, [leaveCurrentThread])

  if (!workspaceId || !threadId) {
    return null
  }

  const workspace = workspaces.find((ws) => ws.workspace_id === workspaceId) ?? null
  const fallbackSidebarThread = (threadsByWorkspace[workspaceId] ?? []).find(
    (item) => item.thread_id === threadId,
  )

  const headerThread =
    activeThread ??
    (fallbackSidebarThread
      ? {
          ...fallbackSidebarThread,
          turns: [],
        }
      : null)

  const userDisplayName = user?.username ?? 'Chuyên viên'
  const userInitial = user?.username ? user.username.charAt(0).toUpperCase() : 'A'

  async function handleSendTurn(query: string) {
    if (!workspaceId || !threadId) return
    await sendMessage(workspaceId, threadId, query)
  }

  function handleSelectCitation(citation: EnrichedCitationOut) {
    const target = citationToSidePanelTarget(citation)
    if (!target) {
      setActionError('Không thể mở nguồn trích dẫn này (thiếu thông tin tài liệu hoặc bản ghi).')
      return
    }
    setSidePanelState({ isOpen: true, target })
  }

  function handleCancelTurn() {
    if (!workspaceId || !threadId) return
    const fallbackProcessingTurn = activeThread?.turns.find(
      (turn) => turn.status === 'PROCESSING' || turn.status === 'RECEIVED',
    )
    void cancelActiveTurn(workspaceId, threadId, fallbackProcessingTurn?.turn_id)
  }

  function handleCancelTurnById(turn: TurnOut) {
    if (!workspaceId || !threadId) return
    void cancelActiveTurn(workspaceId, threadId, turn.turn_id)
  }

  function handleResumeTurn(turn: TurnOut) {
    if (!workspaceId || !threadId) return
    setActionError(null)
    void resumeTurn(workspaceId, threadId, turn.turn_id).catch(() => {
      // Lý do đã được lưu vào sendTurnError trong store
    })
  }

  async function handleRenameThread(newTitle: string) {
    if (!workspaceId || !threadId) return
    setActionError(null)
    try {
      await renameThread(workspaceId, threadId, newTitle)
    } catch (error) {
      setActionError(
        getErrorMessage(error, 'Không thể đổi tên cuộc trò chuyện. Vui lòng thử lại.'),
      )
      throw error
    }
  }

  function handleOpenBookmarkModal(turn: TurnOut) {
    setBookmarkModalTarget({
      turnId: turn.turn_id,
      threadId: turn.thread_id,
      userQuery: turn.user_query,
      finalAnswer: turn.final_answer,
      existingNote: turn.bookmark?.note ?? null,
      isBookmarked: Boolean(turn.bookmark),
    })
  }

  async function handleSaveBookmark(note: string | null) {
    if (!workspaceId || !bookmarkModalTarget) return
    setActionError(null)
    await saveTurnBookmark(
      workspaceId,
      bookmarkModalTarget.threadId,
      bookmarkModalTarget.turnId,
      { note },
    )
  }

  async function handleRemoveBookmark() {
    if (!workspaceId || !bookmarkModalTarget) return
    setActionError(null)
    await removeTurnBookmark(
      workspaceId,
      bookmarkModalTarget.threadId,
      bookmarkModalTarget.turnId,
    )
  }

  async function handleToggleThumbsUp(turn: TurnOut) {
    if (!workspaceId) return
    setActionError(null)
    try {
      if (turn.feedback?.rating === 'GOOD') {
        await removeTurnFeedback(workspaceId, turn.thread_id, turn.turn_id)
      } else {
        await submitTurnFeedback(workspaceId, turn.thread_id, turn.turn_id, {
          rating: 'GOOD',
          reasons: [],
          comment: null,
        })
      }
    } catch (error) {
      setActionError(
        getErrorMessage(error, 'Không thể cập nhật đánh giá cho lượt hỏi đáp này.'),
      )
    }
  }

  function handleOpenFeedbackModal(turn: TurnOut) {
    setFeedbackModalTarget({
      turnId: turn.turn_id,
      threadId: turn.thread_id,
      userQuery: turn.user_query,
      existingFeedback: turn.feedback ?? null,
    })
  }

  async function handleSubmitBadFeedback(payload: {
    reasons: FeedbackReason[]
    comment: string | null
  }) {
    if (!workspaceId || !feedbackModalTarget) return
    setActionError(null)
    await submitTurnFeedback(
      workspaceId,
      feedbackModalTarget.threadId,
      feedbackModalTarget.turnId,
      {
        rating: 'BAD',
        reasons: payload.reasons,
        comment: payload.comment,
      },
    )
  }

  async function handleRemoveBadFeedback() {
    if (!workspaceId || !feedbackModalTarget) return
    setActionError(null)
    await removeTurnFeedback(
      workspaceId,
      feedbackModalTarget.threadId,
      feedbackModalTarget.turnId,
    )
  }

  return (
    <div className="h-full flex flex-col overflow-hidden print:block print:h-auto print:overflow-visible">
      {/* Tầng 1: Header cố định phía trên */}
      <ThreadHeader
        workspaceId={workspaceId}
        workspaceTitle={workspace?.title ?? null}
        thread={headerThread}
        isLoading={isLoadingThread && !activeThread}
        onRenameThread={handleRenameThread}
        onBack={
          returnTo
            ? () => {
                const restoreState: AppraisalRestoreState = {
                  restoreAppraisal: {
                    sectionId: returnTo.sectionId,
                    scrollTop: returnTo.scrollTop,
                    askSession: returnTo.askSession,
                  },
                }
                navigate(returnTo.pathname, { state: restoreState })
              }
            : undefined
        }
        backLabel={returnTo ? 'Quay lại trang thẩm định' : undefined}
        isSidePanelOpen={sidePanelState.isOpen}
        onToggleSidePanel={() => {
          setSidePanelState((s) => ({ isOpen: !s.isOpen, target: null }))
        }}
      />

      <div className="relative flex-1 flex min-h-0 overflow-hidden print:block print:overflow-visible">
      <div className="flex-1 flex flex-col min-w-0 overflow-hidden print:block print:overflow-visible">

      {/* Tầng 2: Vùng danh sách tin nhắn cuộn độc lập */}
      <div className="flex-1 overflow-y-auto px-4 sm:px-8 pt-7 pb-10 print:overflow-visible">
        <div className="max-w-[820px] mx-auto">
          {isLoadingThread && !activeThread ? (
            <div className="py-20 flex flex-col items-center justify-center gap-3 text-sm text-muted">
              <Loader2 className="w-5 h-5 animate-spin text-accent" />
              <span>Đang tải nội dung cuộc trò chuyện...</span>
            </div>
          ) : threadError && !activeThread ? (
            <div className="my-12 max-w-md mx-auto rounded-2xl border border-red-200 bg-red-50/90 p-5 text-sm text-red-700 space-y-3">
              <div className="flex items-start gap-2.5">
                <AlertCircle className="w-4 h-4 mt-0.5 shrink-0 text-red-600" />
                <span>{threadError}</span>
              </div>
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={() => {
                    void loadThread(workspaceId, threadId).catch(() => {})
                  }}
                  className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg text-xs font-medium bg-surface-elevated border border-red-200 text-red-700 hover:bg-red-100 transition-colors cursor-pointer"
                >
                  <RefreshCw className="w-3.5 h-3.5" />
                  <span>Thử lại</span>
                </button>
                <button
                  type="button"
                  onClick={() => navigate(`/workspaces/${workspaceId}`)}
                  className="px-3.5 py-1.5 rounded-lg text-xs font-medium text-red-700 hover:underline cursor-pointer"
                >
                  Quay lại Không gian thẩm định
                </button>
              </div>
            </div>
          ) : (
            <TurnMessageList
              turns={activeThread?.turns ?? []}
              pendingQuery={pendingQuery}
              streamingPhase={streamingPhase}
              statusMessage={statusMessage}
              streamingContent={streamingContent}
              activeIntent={activeIntent}
              activeRunId={activeRunId}
              activeToolName={activeToolName}
              stepsLog={stepsLog}
              onCancelTurn={handleCancelTurn}
              onCancelProcessingTurn={handleCancelTurnById}
              onResumeTurn={handleResumeTurn}
              onOpenBookmarkModal={handleOpenBookmarkModal}
              onToggleThumbsUp={handleToggleThumbsUp}
              onOpenFeedbackModal={handleOpenFeedbackModal}
              highlightedTurnId={highlightedTurnId}
              userDisplayName={userDisplayName}
              userInitial={userInitial}
              onSelectCitation={handleSelectCitation}
            />
          )}
        </div>
      </div>

      {/* Tầng 3: Thanh nhập câu hỏi nổi (Floating Composer) */}
      <div className="print:hidden shrink-0 px-4 sm:px-8 pt-2 pb-5">
        <div className="max-w-[820px] mx-auto space-y-2.5">
          {(sendTurnError || actionError) && (
            <div
              role="alert"
              className="rounded-xl border border-red-200 bg-red-50/90 px-3.5 py-2 text-xs text-red-700 flex items-center justify-between gap-3"
            >
              <div className="flex items-center gap-2 min-w-0">
                <AlertCircle className="w-3.5 h-3.5 text-red-600 shrink-0" />
                <span className="truncate">{sendTurnError ?? actionError}</span>
              </div>
              <button
                type="button"
                onClick={() => {
                  clearSendTurnError()
                  setActionError(null)
                }}
                aria-label="Đóng thông báo lỗi"
                className="p-0.5 rounded-md text-red-600 hover:bg-red-100 transition-colors cursor-pointer shrink-0"
              >
                <X className="w-3.5 h-3.5" />
              </button>
            </div>
          )}

          <ChatPromptBox
            placeholder="Nhập câu hỏi thẩm định tiếp theo..."
            autoFocus
            focusTrigger={threadId}
            isSubmitting={isSendingTurn || hasProcessingTurn}
            statusText={statusMessage}
            disabled={Boolean(threadError && !activeThread)}
            onSubmit={handleSendTurn}
            onCancel={handleCancelTurn}
          />
        </div>
      </div>

      </div>

      {sidePanelState.isOpen && (
        <WorkspaceSidePanel
          workspaceId={workspaceId}
          target={sidePanelState.target}
          onClose={() => setSidePanelState({ isOpen: false, target: null })}
        />
      )}
      </div>

      {/* Modal Đánh dấu (UC-08) */}
      <BookmarkModal
        isOpen={bookmarkModalTarget !== null}
        target={bookmarkModalTarget}
        onClose={() => setBookmarkModalTarget(null)}
        onSave={handleSaveBookmark}
        onRemove={bookmarkModalTarget?.isBookmarked ? handleRemoveBookmark : undefined}
      />

      {/* Modal Đánh giá Phản hồi BAD (UC-09) */}
      <FeedbackModal
        isOpen={feedbackModalTarget !== null}
        target={feedbackModalTarget}
        onClose={() => setFeedbackModalTarget(null)}
        onSubmit={handleSubmitBadFeedback}
        onRemove={
          feedbackModalTarget?.existingFeedback?.rating === 'BAD'
            ? handleRemoveBadFeedback
            : undefined
        }
      />
    </div>
  )
}
