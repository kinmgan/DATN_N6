import { AlertCircle, Loader2, RefreshCw, X } from 'lucide-react'
import { useEffect, useRef } from 'react'
import { useNavigate, useParams } from 'react-router'
import { ThreadHeader } from '@/components/conversation/ThreadHeader'
import { TurnMessageList } from '@/components/conversation/TurnMessageList'
import { ChatPromptBox } from '@/components/workspace/ChatPromptBox'
import { useAuthStore } from '@/stores/auth.store'
import { useConversationStore } from '@/stores/conversation.store'
import { useWorkspaceStore } from '@/stores/workspace.store'

export default function ThreadDetailPage() {
  const { workspaceId, threadId } = useParams<{
    workspaceId: string
    threadId: string
  }>()
  const navigate = useNavigate()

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
    loadThread,
    sendMessage,
    cancelActiveTurn,
    clearSendTurnError,
    resetCurrentThread,
  } = useConversationStore()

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
  const isCurrentMatched =
    currentThread !== null &&
    currentThread.workspace_id === workspaceId &&
    currentThread.thread_id === threadId

  const activeThread = isCurrentMatched ? currentThread : null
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

  function handleCancelTurn() {
    if (!workspaceId || !threadId) return
    void cancelActiveTurn(workspaceId, threadId)
  }

  return (
    <div className="h-full flex flex-col overflow-hidden bg-page">
      {/* Tầng 1: Header cố định phía trên */}
      <ThreadHeader
        workspaceId={workspaceId}
        workspaceTitle={workspace?.title ?? null}
        thread={headerThread}
        isLoading={isLoadingThread && !activeThread}
      />

      {/* Tầng 2: Vùng danh sách tin nhắn cuộn độc lập */}
      <div className="flex-1 overflow-y-auto px-4 sm:px-8 py-6">
        <div className="max-w-3xl mx-auto">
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
                    void loadThread(workspaceId, threadId).catch(() => { })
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
              onCancelTurn={handleCancelTurn}
              userDisplayName={userDisplayName}
              userInitial={userInitial}
            />
          )}
        </div>
      </div>

      {/* Tầng 3: Thanh nhập câu hỏi dính đáy màn hình */}
      <div className="shrink-0 border-t border-line/70 bg-page/95 backdrop-blur-xs px-4 sm:px-8 py-3.5">
        <div className="max-w-3xl mx-auto space-y-2.5">
          {sendTurnError && (
            <div
              role="alert"
              className="rounded-xl border border-red-200 bg-red-50/90 px-3.5 py-2 text-xs text-red-700 flex items-center justify-between gap-3"
            >
              <div className="flex items-center gap-2 min-w-0">
                <AlertCircle className="w-3.5 h-3.5 text-red-600 shrink-0" />
                <span className="truncate">{sendTurnError}</span>
              </div>
              <button
                type="button"
                onClick={clearSendTurnError}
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
            isSubmitting={isSendingTurn}
            statusText={statusMessage}
            disabled={Boolean(threadError && !activeThread)}
            onSubmit={handleSendTurn}
            onCancel={handleCancelTurn}
          />
        </div>
      </div>
    </div>
  )
}


