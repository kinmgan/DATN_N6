import type { EnrichedCitationOut, FeedbackReason, TurnOut } from '@shared/index'
import { AlertCircle, Loader2, RefreshCw, X } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { useNavigate, useParams, useSearchParams } from 'react-router'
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
import { OverviewSidePanel } from '@/components/overview/OverviewSidePanel'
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
  const [searchParams] = useSearchParams()
  const targetTurnIdFromQuery = searchParams.get('turnId')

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
    activeStep,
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
    resetCurrentThread,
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
  }>({ isOpen: false, target: null })
  // Khung Tổng quan và khung Tra cứu nguồn dùng chung vị trí bên phải: chỉ mở một khung tại một thời điểm
  const [isOverviewOpen, setIsOverviewOpen] = useState(false)
  const [promptPrefill, setPromptPrefill] = useState<{ id: number; text: string } | null>(null)

  // Phím tắt Ctrl+K / Cmd+K: bật/tắt Split Side Panel (chế độ tra cứu)
  useEffect(() => {
    function onKeyDown(event: KeyboardEvent) {
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'k') {
        event.preventDefault()
        setIsOverviewOpen(false)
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

  const isMountedRef = useRef(false)

  // Dọn dẹp trạng thái Thread hiện tại khi thực sự rời khỏi màn hình hội thoại
  // (Tránh việc React StrictMode chạy mount -> cleanup -> remount làm abort luồng SSE vừa tạo)
  useEffect(() => {
    isMountedRef.current = true
    return () => {
      isMountedRef.current = false
      queueMicrotask(() => {
        if (!isMountedRef.current) {
          resetCurrentThread()
        }
      })
    }
  }, [resetCurrentThread])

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
    setIsOverviewOpen(false)
    setSidePanelState({ isOpen: true, target })
  }

  function handleAskAboutOverviewSelection(sel: { text: string; source: string }) {
    const quote = sel.text.length > 1000 ? `${sel.text.slice(0, 1000).trimEnd()}…` : sel.text
    const header = sel.source
      ? `Về đoạn sau trong mục "${sel.source}" của trang Tổng quan:`
      : 'Về đoạn sau trong trang Tổng quan:'
    setPromptPrefill((prev) => ({
      id: (prev?.id ?? 0) + 1,
      text: `${header}
"${quote}"

Câu hỏi: `,
    }))
  }

  function handleCancelTurn() {
    if (!workspaceId || !threadId) return
    void cancelActiveTurn(workspaceId, threadId)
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
    <div className="h-full flex flex-col overflow-hidden bg-page">
      {/* Tầng 1: Header cố định phía trên */}
      <ThreadHeader
        workspaceId={workspaceId}
        workspaceTitle={workspace?.title ?? null}
        thread={headerThread}
        isLoading={isLoadingThread && !activeThread}
        onRenameThread={handleRenameThread}
        isSidePanelOpen={sidePanelState.isOpen}
        onToggleSidePanel={() => {
          setIsOverviewOpen(false)
          setSidePanelState((s) => ({ isOpen: !s.isOpen, target: null }))
        }}
        isOverviewOpen={isOverviewOpen}
        onToggleOverview={() => {
          setSidePanelState({ isOpen: false, target: null })
          setIsOverviewOpen((open) => !open)
        }}
      />

      <div className="flex-1 flex min-h-0 overflow-hidden">
      <div className="flex-1 flex flex-col min-w-0 overflow-hidden">

      {/* Tầng 2: Vùng danh sách tin nhắn cuộn độc lập */}
      <div className="flex-1 overflow-y-auto px-4 sm:px-8 pt-7 pb-10">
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
                  className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg text-xs font-medium bg-white border border-red-200 text-red-700 hover:bg-red-100 transition-colors cursor-pointer"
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
              activeStep={activeStep}
              activeToolName={activeToolName}
              stepsLog={stepsLog}
              onCancelTurn={handleCancelTurn}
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
      <div className="shrink-0 bg-gradient-to-t from-page via-page/95 to-transparent px-4 sm:px-8 pt-2 pb-5">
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
            prefill={promptPrefill}
            isSubmitting={isSendingTurn}
            statusText={statusMessage}
            disabled={Boolean(threadError && !activeThread)}
            onSubmit={handleSendTurn}
            onCancel={handleCancelTurn}
          />
        </div>
      </div>

      </div>

      {isOverviewOpen && (
        <OverviewSidePanel
          workspaceId={workspaceId}
          onClose={() => setIsOverviewOpen(false)}
          onAskAboutSelection={handleAskAboutOverviewSelection}
        />
      )}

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
