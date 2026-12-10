import type { EnrichedCitationOut } from '@shared/index'
import { ArrowUp, ExternalLink, Maximize2, Minus, Square, X } from 'lucide-react'
import { type KeyboardEvent, useEffect, useRef, useState } from 'react'
import { Link } from 'react-router'
import { TurnMessageList } from '@/components/conversation/TurnMessageList'
import { getErrorMessage } from '@/lib/api-client'
import { conversationService } from '@/services/conversation.service'
import { useAuthStore } from '@/stores/auth.store'
import { useConversationStore } from '@/stores/conversation.store'
import { useWorkspaceStore } from '@/stores/workspace.store'
import { buildAskQuery, buildAskThreadTitle } from './askWidgetUtils'

export interface AskWidgetContext {
  /** Đoạn được bôi đen */
  text: string
  /** Tiêu đề khối chứa đoạn bôi đen */
  source: string
}

export interface AskWidgetProps {
  workspaceId: string
  context: AskWidgetContext
  onClose: () => void
  onSelectCitation?: (citation: EnrichedCitationOut) => void
}

export function AskWidget({ workspaceId, context, onClose, onSelectCitation }: AskWidgetProps) {
  const [threadId, setThreadId] = useState<string | null>(null)
  const [input, setInput] = useState('')
  const [minimized, setMinimized] = useState(false)
  const [localError, setLocalError] = useState<string | null>(null)
  const [isCreating, setIsCreating] = useState(false)
  // Đánh dấu khi chuyên viên chuyển sang màn hội thoại đầy đủ: không hủy lượt đang chạy
  const handoffRef = useRef(false)
  const inputRef = useRef<HTMLTextAreaElement | null>(null)

  const user = useAuthStore((state) => state.user)
  const currentThread = useConversationStore((s) => s.currentThread)
  const isSendingTurn = useConversationStore((s) => s.isSendingTurn)
  const sendTurnError = useConversationStore((s) => s.sendTurnError)
  const pendingQuery = useConversationStore((s) => s.pendingQuery)
  const streamingPhase = useConversationStore((s) => s.streamingPhase)
  const statusMessage = useConversationStore((s) => s.statusMessage)
  const streamingContent = useConversationStore((s) => s.streamingContent)
  const activeIntent = useConversationStore((s) => s.activeIntent)
  const activeRunId = useConversationStore((s) => s.activeRunId)
  const activeStep = useConversationStore((s) => s.activeStep)
  const activeToolName = useConversationStore((s) => s.activeToolName)
  const stepsLog = useConversationStore((s) => s.stepsLog)

  const ownThread = currentThread && currentThread.thread_id === threadId ? currentThread : null
  const turns = ownThread?.turns ?? []
  const busy = isCreating || isSendingTurn

  useEffect(() => {
    // Chờ một nhịp để nút "Hỏi về đoạn này" gỡ xong rồi mới nhận tiêu điểm
    const timer = window.setTimeout(() => inputRef.current?.focus(), 50)
    return () => window.clearTimeout(timer)
  }, [])

  // Đóng/rời trang giữa chừng: hủy lượt đang chạy bằng cơ chế cancel hiện có để không treo turn
  useEffect(() => {
    return () => {
      if (handoffRef.current) return
      const state = useConversationStore.getState()
      const thread = state.currentThread
      if (state.isSendingTurn && thread && thread.workspace_id === workspaceId) {
        void state.cancelActiveTurn(workspaceId, thread.thread_id)
      }
    }
  }, [workspaceId])

  async function handleSend() {
    const question = input.trim()
    if (!question || busy) return
    setLocalError(null)
    setInput('')
    try {
      let activeThreadId = threadId
      let query = question
      if (!activeThreadId) {
        setIsCreating(true)
        const created = await conversationService.createThread(workspaceId, {
          title: buildAskThreadTitle(context.text),
        })
        activeThreadId = created.thread_id
        useWorkspaceStore.getState().upsertWorkspaceThread(workspaceId, {
          thread_id: created.thread_id,
          workspace_id: created.workspace_id,
          title: created.title,
          created_at: created.created_at,
          updated_at: created.updated_at,
        })
        // Nạp thread vào store dùng chung để luồng SSE cập nhật đúng thread này
        await useConversationStore.getState().loadThread(workspaceId, activeThreadId)
        setThreadId(activeThreadId)
        setIsCreating(false)
        query = buildAskQuery(context.source, context.text, question)
      }
      await useConversationStore.getState().sendMessage(workspaceId, activeThreadId, query)
    } catch (error) {
      setIsCreating(false)
      setInput(question)
      setLocalError(getErrorMessage(error, 'Không thể gửi câu hỏi. Vui lòng thử lại.'))
    }
  }

  function handleKeyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === 'Enter' && !event.shiftKey && !event.nativeEvent.isComposing) {
      event.preventDefault()
      void handleSend()
    }
  }

  function handleCancel() {
    if (threadId) void useConversationStore.getState().cancelActiveTurn(workspaceId, threadId)
  }

  function handleResume(turnId: string) {
    if (!threadId) return
    setLocalError(null)
    void useConversationStore
      .getState()
      .resumeTurn(workspaceId, threadId, turnId)
      .catch(() => {
        // Lý do đã được lưu vào sendTurnError trong store
      })
  }

  const errorText = localError ?? sendTurnError

  if (minimized) {
    return (
      <div className="fixed bottom-4 right-4 z-50 flex items-center gap-1 rounded-xl border border-line bg-surface-elevated shadow-xl pl-3 pr-1 py-1.5">
        <span className="max-w-52 truncate text-xs font-medium text-heading">
          Hỏi nhanh: {context.source || 'Trang thẩm định'}
        </span>
        {busy && <span className="w-2 h-2 rounded-full bg-accent animate-pulse" />}
        <button
          type="button"
          onClick={() => setMinimized(false)}
          aria-label="Mở rộng khung hỏi nhanh"
          className="p-1.5 rounded-lg text-muted hover:text-heading hover:bg-surface cursor-pointer"
        >
          <Maximize2 className="w-3.5 h-3.5" />
        </button>
        <button
          type="button"
          onClick={onClose}
          aria-label="Đóng khung hỏi nhanh"
          className="p-1.5 rounded-lg text-muted hover:text-heading hover:bg-surface cursor-pointer"
        >
          <X className="w-3.5 h-3.5" />
        </button>
      </div>
    )
  }

  return (
    <aside
      role="dialog"
      aria-label="Hỏi nhanh về đoạn đã chọn"
      className="print:hidden fixed bottom-4 right-4 z-50 flex w-[min(24rem,calc(100vw-2rem))] max-h-[min(34rem,calc(100vh-2rem))] flex-col overflow-hidden rounded-2xl border border-line bg-surface-elevated shadow-2xl"
    >
      <header className="flex items-center gap-1 border-b border-line px-3 py-2">
        <h2 className="flex-1 min-w-0 truncate text-sm font-semibold text-heading">Hỏi nhanh</h2>
        {threadId && (
          <Link
            to={`/workspaces/${encodeURIComponent(workspaceId)}/threads/${encodeURIComponent(threadId)}`}
            onClick={() => {
              handoffRef.current = true
            }}
            title="Mở trong màn hội thoại đầy đủ"
            className="inline-flex items-center gap-1 rounded-lg px-1.5 py-1 text-[11px] font-medium text-accent-hover hover:bg-surface"
          >
            <ExternalLink className="w-3 h-3" />
            Mở trong màn hội thoại đầy đủ
          </Link>
        )}
        <button
          type="button"
          onClick={() => setMinimized(true)}
          aria-label="Thu nhỏ"
          className="p-1.5 rounded-lg text-muted hover:text-heading hover:bg-surface cursor-pointer"
        >
          <Minus className="w-3.5 h-3.5" />
        </button>
        <button
          type="button"
          onClick={onClose}
          aria-label="Đóng"
          className="p-1.5 rounded-lg text-muted hover:text-heading hover:bg-surface cursor-pointer"
        >
          <X className="w-3.5 h-3.5" />
        </button>
      </header>

      <div className="border-b border-line bg-surface px-3 py-2 text-xs text-muted">
        {context.source && <p className="font-medium text-heading">Mục: {context.source}</p>}
        <p className="mt-0.5 line-clamp-3 italic">“{context.text}”</p>
      </div>

      {(turns.length > 0 || pendingQuery) && (
        <div className="flex-1 min-h-0 overflow-y-auto px-3 py-2">
          <TurnMessageList
            turns={turns}
            pendingQuery={pendingQuery}
            streamingPhase={streamingPhase}
            statusMessage={statusMessage}
            streamingContent={streamingContent}
            activeIntent={activeIntent}
            activeRunId={activeRunId}
            activeStep={activeStep}
            activeToolName={activeToolName}
            stepsLog={stepsLog}
            onCancelTurn={handleCancel}
            onResumeTurn={(turn) => handleResume(turn.turn_id)}
            userDisplayName={user?.username ?? 'Chuyên viên'}
            userInitial={(user?.username ?? 'C').charAt(0).toUpperCase()}
            onSelectCitation={onSelectCitation}
          />
        </div>
      )}

      {errorText && (
        <p role="alert" className="mx-3 mb-1 rounded-lg bg-red-50 px-2.5 py-1.5 text-xs text-red-700">
          {errorText}
        </p>
      )}

      <div className="flex items-end gap-2 border-t border-line p-2.5">
        <textarea
          ref={inputRef}
          value={input}
          onChange={(event) => setInput(event.target.value)}
          onKeyDown={handleKeyDown}
          disabled={busy}
          rows={2}
          placeholder="Bạn muốn hỏi gì về đoạn này?"
          className="flex-1 resize-none rounded-lg border border-line bg-surface-elevated px-2.5 py-1.5 text-sm text-heading outline-none focus:border-accent disabled:opacity-60"
        />
        {isSendingTurn ? (
          <button
            type="button"
            onClick={handleCancel}
            aria-label="Dừng phản hồi"
            className="p-2 rounded-lg bg-red-600 text-white cursor-pointer"
          >
            <Square className="w-4 h-4" />
          </button>
        ) : (
          <button
            type="button"
            onClick={() => void handleSend()}
            disabled={busy || !input.trim()}
            aria-label="Gửi câu hỏi"
            className="p-2 rounded-lg bg-brand text-white disabled:opacity-50 disabled:cursor-not-allowed cursor-pointer"
          >
            <ArrowUp className="w-4 h-4" />
          </button>
        )}
      </div>
    </aside>
  )
}
