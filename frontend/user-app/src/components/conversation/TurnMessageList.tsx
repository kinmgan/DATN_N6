import type {
  AgentStepLogItem,
  EnrichedCitationOut,
  IntentLabel,
  TerminationReason,
  TurnOut,
  TurnStatus,
  TurnStreamingPhase,
} from '@shared/index'
import {
  AlertTriangle,
  Ban,
  Bookmark,
  BookmarkCheck,
  Bot,
  Check,
  CheckCircle2,
  Clock,
  Copy,
  Loader2,
  Play,
  Sparkles,
  Square,
  StickyNote,
  ThumbsDown,
  ThumbsUp,
  XCircle,
} from 'lucide-react'
import { type ReactNode, useEffect, useRef, useState } from 'react'
import {
  buildCitationIdMap,
  buildNumberedCitations,
} from '@/components/investigation/citationUtils'
import { CicConfirmationCard } from './CicConfirmationCard'
import { type CitationRenderContext, renderMarkdownContent } from './markdownRenderer'
import { StepTimeline, getFriendlyToolLabel } from './StepTimeline'

export interface TurnMessageListProps {
  turns: TurnOut[]
  pendingQuery?: string | null
  streamingPhase?: TurnStreamingPhase
  statusMessage?: string | null
  streamingContent?: string
  activeIntent?: IntentLabel | null
  activeRunId?: string | null
  activeToolName?: string | null
  stepsLog?: AgentStepLogItem[]
  onCancelTurn?: () => void
  onCancelProcessingTurn?: (turn: TurnOut) => void
  onResumeTurn?: (turn: TurnOut) => void
  onOpenBookmarkModal?: (turn: TurnOut) => void
  onToggleThumbsUp?: (turn: TurnOut) => Promise<void> | void
  onOpenFeedbackModal?: (turn: TurnOut) => void
  highlightedTurnId?: string | null
  userDisplayName?: string
  userInitial?: string
  onSelectCitation?: (citation: EnrichedCitationOut) => void
}


function formatTurnTime(isoDate: string): string {
  const date = new Date(isoDate)
  if (Number.isNaN(date.getTime())) return ''
  const hours = String(date.getHours()).padStart(2, '0')
  const minutes = String(date.getMinutes()).padStart(2, '0')
  return `${hours}:${minutes}`
}


function getTurnStatusMeta(status: TurnStatus): {
  label: string
  icon: ReactNode
  className: string
} | null {
  switch (status) {
    case 'COMPLETED':
    case 'OUT_OF_SCOPE':
      return null
    case 'RECEIVED':
    case 'PROCESSING':
      return {
        label: 'Đang xử lý',
        icon: <Loader2 className="w-2.5 h-2.5 animate-spin text-accent" />,
        className: 'bg-champagne-light/70 text-heading border-accent/40',
      }
    case 'CANCELED':
      return {
        label: 'Đã hủy',
        icon: <Ban className="w-2.5 h-2.5 text-amber-600" />,
        className: 'bg-amber-50 text-amber-800 border-amber-200',
      }
    case 'FAILED':
      return {
        label: 'Lỗi xử lý',
        icon: <XCircle className="w-2.5 h-2.5 text-red-600" />,
        className: 'bg-red-50 text-red-700 border-red-200',
      }
  }
}

function getTerminationMeta(
  reason?: TerminationReason | string | null,
): {
  label: string
  icon: ReactNode
  isAlert: boolean
  className: string
} | null {
  if (!reason) return null

  switch (reason) {
    case 'GOAL_REACHED':
      return {
        label: 'Đủ bằng chứng',
        icon: <CheckCircle2 className="w-3 h-3 text-emerald-600" />,
        isAlert: false,
        className: 'text-emerald-700 font-medium',
      }
    case 'ANSWERED_FROM_CONTEXT':
      return {
        label: 'Trả lời từ ngữ cảnh',
        icon: <Sparkles className="w-3 h-3 text-accent" />,
        isAlert: false,
        className: 'text-muted',
      }
    case 'INSUFFICIENT_EVIDENCE':
      return {
        label: 'Thiếu căn cứ',
        icon: <AlertTriangle className="w-2.5 h-2.5 text-amber-600" />,
        isAlert: true,
        className: 'bg-amber-50 text-amber-800 border-amber-200',
      }
    case 'MAX_STEPS_EXCEEDED':
    case 'MAX_STEPS_REACHED':
    case 'TOOL_CALL_LIMIT_REACHED':
      return {
        label: 'Chạm giới hạn tra cứu',
        icon: <Clock className="w-2.5 h-2.5 text-amber-600" />,
        isAlert: true,
        className: 'bg-amber-50 text-amber-800 border-amber-200',
      }
    case 'TIMEOUT':
    case 'TIMEOUT_REACHED':
      return {
        label: 'Hết thời gian xử lý',
        icon: <Clock className="w-2.5 h-2.5 text-amber-600" />,
        isAlert: true,
        className: 'bg-amber-50 text-amber-800 border-amber-200',
      }
    case 'EXTERNAL_SOURCE_ERROR':
      return {
        label: 'Lỗi nguồn tra cứu',
        icon: <AlertTriangle className="w-2.5 h-2.5 text-amber-600" />,
        isAlert: true,
        className: 'bg-amber-50 text-amber-800 border-amber-200',
      }
    default:
      return null
  }
}

function getStreamingHeadline(
  phase: TurnStreamingPhase,
  activeToolName: string | null,
): string {
  switch (phase) {
    case 'receiving':
    case 'intent_routing':
    case 'run_starting':
    case 'thinking_step_0':
      return 'Đang phân tích câu hỏi...'
    case 'thinking_step':
      return 'Đang tổng hợp dữ liệu...'
    case 'tool_execution':
      return activeToolName
        ? `Đang ${getFriendlyToolLabel(activeToolName).toLowerCase()}...`
        : 'Đang tra cứu dữ liệu hồ sơ...'
    case 'force_final_synthesis':
      return 'Đang tổng hợp kết luận...'
    case 'streaming_answer':
      return 'Đang viết câu trả lời...'
    case 'canceling':
      return 'Đang dừng...'
    case 'idle':
    default:
      return 'Đang xử lý...'
  }
}

export function TurnMessageList({
  turns,
  pendingQuery = null,
  streamingPhase = 'idle',
  streamingContent = '',
  activeToolName = null,
  stepsLog = [],
  onCancelTurn,
  onCancelProcessingTurn,
  onResumeTurn,
  onOpenBookmarkModal,
  onToggleThumbsUp,
  onOpenFeedbackModal,
  highlightedTurnId = null,
  userDisplayName = 'Chuyên viên',
  userInitial = 'A',
  onSelectCitation,
}: TurnMessageListProps) {
  const bottomRef = useRef<HTMLDivElement | null>(null)
  const [copiedTurnId, setCopiedTurnId] = useState<string | null>(null)
  const [submittingThumbsUpId, setSubmittingThumbsUpId] = useState<string | null>(null)
  const copyTimerRef = useRef<number | null>(null)

  useEffect(() => {
    return () => {
      if (copyTimerRef.current !== null) {
        window.clearTimeout(copyTimerRef.current)
      }
    }
  }, [])

  useEffect(() => {
    if (highlightedTurnId) return
    bottomRef.current?.scrollIntoView({ behavior: 'smooth', block: 'end' })
  }, [
    turns.length,
    pendingQuery,
    streamingPhase,
    streamingContent,
    stepsLog.length,
    highlightedTurnId,
  ])

  useEffect(() => {
    if (!highlightedTurnId || turns.length === 0) return
    const targetEl = document.getElementById(`turn-${highlightedTurnId}`)
    if (targetEl) {
      targetEl.scrollIntoView({ behavior: 'smooth', block: 'center' })
    }
  }, [highlightedTurnId, turns.length])

  async function handleCopyAnswer(turnId: string, answer: string | null) {
    if (!answer) return
    try {
      await navigator.clipboard.writeText(answer)
      setCopiedTurnId(turnId)
      if (copyTimerRef.current !== null) {
        window.clearTimeout(copyTimerRef.current)
      }
      copyTimerRef.current = window.setTimeout(() => {
        setCopiedTurnId((curr) => (curr === turnId ? null : curr))
      }, 2000)
    } catch {
      // Bỏ qua nếu trình duyệt chặn quyền clipboard
    }
  }

  async function handleThumbsUpClick(turn: TurnOut) {
    if (!onToggleThumbsUp || submittingThumbsUpId === turn.turn_id) return
    setSubmittingThumbsUpId(turn.turn_id)
    try {
      await onToggleThumbsUp(turn)
    } finally {
      setSubmittingThumbsUpId((curr) => (curr === turn.turn_id ? null : curr))
    }
  }

  if (turns.length === 0 && !pendingQuery) {
    return (
      <div className="py-16 text-center space-y-2">
        <div className="w-11 h-11 rounded-2xl bg-surface border border-line mx-auto flex items-center justify-center text-accent">
          <Sparkles className="w-5 h-5" />
        </div>
        <p className="text-sm font-medium text-heading">
          Cuộc trò chuyện đã sẵn sàng
        </p>
        <p className="text-xs text-muted max-w-md mx-auto leading-relaxed">
          Hãy nhập câu hỏi thẩm định ở khung bên dưới để bắt đầu trao đổi với Trợ lý AI.
        </p>
      </div>
    )
  }

  const streamingHeadline = getStreamingHeadline(streamingPhase, activeToolName)

  return (
    <div className="space-y-10">
      {turns.map((turn, turnIndex) => {
        const timeStr = formatTurnTime(turn.created_at)
        const statusMeta = getTurnStatusMeta(turn.status)
        const terminationMeta =
          turn.investigation_run_id !== null
            ? getTerminationMeta(turn.termination_reason)
            : null
        const isCompletedOrOutOfScope =
          turn.status === 'COMPLETED' || turn.status === 'OUT_OF_SCOPE'
        const isBookmarked = Boolean(turn.bookmark)
        const bookmarkNote = turn.bookmark?.note ?? null
        const feedbackRating = turn.feedback?.rating ?? null
        const badReasonsCount =
          feedbackRating === 'BAD' ? (turn.feedback?.reasons?.length ?? 0) : 0
        const isHighlighted = highlightedTurnId === turn.turn_id
        const isCopied = copiedTurnId === turn.turn_id
        const isSubmittingGood = submittingThumbsUpId === turn.turn_id
        const evidences = turn.evidences ?? []
        // Chỉ lượt cuối, và không khi đang xử lý câu hỏi khác
        const showResume =
          Boolean(onResumeTurn) &&
          turn.can_resume === true &&
          !pendingQuery &&
          turnIndex === turns.length - 1
        const numberedCitations = buildNumberedCitations(evidences)
        const citeCtx: CitationRenderContext | undefined = onSelectCitation
          ? {
              byNumber: new Map(
                numberedCitations.map((n) => [n.number, n.citation]),
              ),
              byId: buildCitationIdMap(numberedCitations),
              onSelect: onSelectCitation,
            }
          : undefined

        return (
          <div
            key={turn.turn_id}
            id={`turn-${turn.turn_id}`}
            className={`space-y-7 rounded-2xl transition-all duration-300 ${
              isHighlighted
                ? 'p-4 -mx-4 ring-2 ring-accent/60 bg-champagne-light/25'
                : ''
            }`}
          >
            {/* 1. Tin nhắn Chuyên viên (User) - Căn phải, nền nhẹ */}
            <div className="flex items-start justify-end gap-3">
              <div className="max-w-[85%] sm:max-w-[76%] space-y-1.5">
                <div className="flex items-center justify-end gap-1.5 text-xs text-muted px-1">
                  <span className="font-medium text-body">{userDisplayName}</span>
                  {timeStr && (
                    <>
                      <span>{timeStr}</span>
                    </>
                  )}
                </div>

                <div className="rounded-2xl rounded-tr-sm bg-bubble-user border border-bubble-user-line text-heading px-4 py-3 text-[15px] leading-relaxed whitespace-pre-wrap break-words shadow-2xs">
                  {turn.user_query}
                </div>
              </div>

              <div
                aria-hidden="true"
                className="w-8 h-8 rounded-full bg-bubble-user text-heading border border-bubble-user-line flex items-center justify-center text-xs font-semibold shrink-0 mt-6"
              >
                {userInitial}
              </div>
            </div>

            {/* 2. Phản hồi Trợ lý AI (Assistant) - Có khung tách biệt rõ với badge trên và icon dưới */}
            <div className="flex items-start justify-start gap-3.5">
              <div
                aria-hidden="true"
                className="w-8 h-8 rounded-xl bg-slate-100 border border-slate-200/90 text-[#123A4D] flex items-center justify-center shrink-0 mt-6"
              >
                <Bot className="w-4 h-4" />
              </div>

              <div className="flex-1 min-w-0 space-y-3">
                <div className="flex flex-wrap items-center gap-x-2 gap-y-1 text-xs text-muted px-1">
                  <span className="font-semibold text-heading">Trợ lý Thẩm định AI</span>

                  {statusMeta && (
                    <span
                      className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-semibold border ${statusMeta.className}`}
                    >
                      {statusMeta.icon}
                      <span>{statusMeta.label}</span>
                    </span>
                  )}

                  {terminationMeta?.isAlert && (
                    <span
                      className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-semibold border ${terminationMeta.className}`}
                    >
                      {terminationMeta.icon}
                      <span>{terminationMeta.label}</span>
                    </span>
                  )}

                  {terminationMeta && !terminationMeta.isAlert && (
                    <>
                      <span
                        className={`inline-flex items-center gap-1 ${terminationMeta.className}`}
                      >
                        {terminationMeta.icon}
                        <span>{terminationMeta.label}</span>
                      </span>
                    </>
                  )}
                </div>

                <div className="rounded-2xl rounded-tl-sm bg-surface-elevated border border-line px-6 py-5 shadow-sm">
                  {turn.final_answer ? (
                    <>
                      {renderMarkdownContent(turn.final_answer, citeCtx)}

                      {/* Tổng hợp nguồn trích dẫn gọn gàng cuối câu trả lời */}
                      {numberedCitations.length > 0 && onSelectCitation && (
                        <div className="mt-5 pt-3.5 border-t border-slate-100 space-y-2">
                          <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                            Nguồn tham chiếu ({numberedCitations.length})
                          </div>
                          <ul className="space-y-1">
                            {numberedCitations.map(({ number, citation }) => {
                              const title =
                                citation.source_type === 'EXTERNAL_RECORD'
                                  ? (citation.system_name ?? citation.system_code ?? 'Hệ thống ngoài')
                                  : (citation.doc_title ?? 'Tài liệu hồ sơ')
                              const pageText =
                                citation.source_type !== 'EXTERNAL_RECORD' && citation.page_number
                                  ? `Tr. ${citation.page_number}`
                                  : null
                              return (
                                <li key={citation.citation_id}>
                                  <button
                                    type="button"
                                    onClick={() => onSelectCitation(citation)}
                                    className="group/src flex items-baseline gap-2 w-full rounded-lg px-2 py-1 -mx-2 text-left text-xs text-slate-600 hover:bg-slate-50 hover:text-slate-900 transition-colors cursor-pointer"
                                  >
                                    <span className="inline-flex h-[18px] min-w-[18px] shrink-0 items-center justify-center rounded bg-slate-100 px-1 text-[10px] font-semibold tabular-nums text-slate-600 group-hover/src:bg-[#123A4D] group-hover/src:text-white transition-colors">
                                      {number}
                                    </span>
                                    <span className="truncate font-medium">{title}</span>
                                    {pageText && (
                                      <span className="shrink-0 text-[11px] text-slate-400 tabular-nums">
                                        · {pageText}
                                      </span>
                                    )}
                                  </button>
                                </li>
                              )
                            })}
                          </ul>
                        </div>
                      )}
                    </>
                  ) : turn.status === 'PROCESSING' || turn.status === 'RECEIVED' ? (
                    <div
                      role="status"
                      aria-live="polite"
                      className="flex items-center justify-between gap-3 rounded-xl bg-champagne-light/60 border border-accent/30 px-3 py-2 text-xs text-heading"
                    >
                      <div className="flex items-center gap-2 min-w-0">
                        <Loader2 className="w-3.5 h-3.5 animate-spin text-accent shrink-0" />
                        <span className="font-semibold shrink-0">[Đang xử lý]</span>
                        <span className="text-body truncate">
                          Đang xử lý câu hỏi ở tiến trình nền, kết quả sẽ tự động cập nhật...
                        </span>
                      </div>

                      {onCancelProcessingTurn && (
                        <button
                          type="button"
                          onClick={() => onCancelProcessingTurn(turn)}
                          className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md text-[11px] font-medium bg-surface-elevated/90 border border-red-200 text-red-600 hover:bg-red-50 transition-colors shrink-0 cursor-pointer"
                        >
                          <Square className="w-2.5 h-2.5 fill-current" />
                          <span>Dừng</span>
                        </button>
                      )}
                    </div>
                  ) : (
                    <p className="text-[15px] text-muted italic">
                      Chưa có nội dung phản hồi cho lượt trao đổi này.
                    </p>
                  )}
                </div>

                {showResume && (
                  <button
                    type="button"
                    onClick={() => onResumeTurn?.(turn)}
                    title="Tiếp tục từ bước đã làm xong, không tra cứu lại từ đầu"
                    className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg text-xs font-medium bg-champagne-light/70 border border-accent/40 text-heading hover:bg-champagne-light transition-colors cursor-pointer"
                  >
                    <Play className="w-3.5 h-3.5" />
                    <span>Chạy tiếp</span>
                  </button>
                )}

                <CicConfirmationCard turnId={turn.turn_id} />

                {/* Thẻ ghi chú đánh dấu (nếu lượt này đã được bookmark kèm note) */}
                {isBookmarked && bookmarkNote && (
                  <div className="flex items-start gap-2 rounded-xl bg-earth-soft border border-earth-sand px-3.5 py-2 text-xs text-heading">
                    <StickyNote className="w-3.5 h-3.5 mt-0.5 text-accent shrink-0" />
                    <div className="min-w-0 flex-1">
                      <span className="font-semibold">Ghi chú đánh dấu: </span>
                      <span className="text-body whitespace-pre-wrap break-words">
                        {bookmarkNote}
                      </span>
                    </div>
                  </div>
                )}

                {/* Thanh công cụ lượt hỏi đáp (icon-only) & thời gian */}
                {(isCompletedOrOutOfScope || timeStr) && (
                  <div className="flex flex-wrap items-center gap-1 pt-0.5 px-0.5 text-[11px] text-muted">
                    {isCompletedOrOutOfScope && (
                      <>
                        {/* 1. Nút Sao chép */}
                        <button
                          type="button"
                          onClick={() => void handleCopyAnswer(turn.turn_id, turn.final_answer)}
                          disabled={!turn.final_answer}
                          title={isCopied ? 'Đã sao chép' : 'Sao chép nội dung trả lời'}
                          aria-label={isCopied ? 'Đã sao chép' : 'Sao chép nội dung trả lời'}
                          className={`p-1.5 rounded-lg transition-colors cursor-pointer disabled:opacity-40 ${
                            isCopied
                              ? 'bg-emerald-50 text-emerald-600'
                              : 'text-muted hover:text-heading hover:bg-platinum/70'
                          }`}
                        >
                          {isCopied ? (
                            <Check className="w-3.5 h-3.5" />
                          ) : (
                            <Copy className="w-3.5 h-3.5" />
                          )}
                        </button>

                        {/* 2. Nút Đánh dấu (UC-08 - Phương án A: Luôn mở BookmarkModal) */}
                        {onOpenBookmarkModal && (
                          <button
                            type="button"
                            onClick={() => onOpenBookmarkModal(turn)}
                            title={
                              isBookmarked
                                ? 'Chỉnh sửa ghi chú hoặc gỡ đánh dấu'
                                : 'Lưu đánh dấu lượt hỏi đáp này'
                            }
                            aria-label={
                              isBookmarked ? 'Đã đánh dấu' : 'Lưu đánh dấu lượt hỏi đáp này'
                            }
                            className={`p-1.5 rounded-lg transition-colors cursor-pointer ${
                              isBookmarked
                                ? 'bg-amber-50 text-amber-600 hover:bg-amber-100/80'
                                : 'text-muted hover:text-heading hover:bg-platinum/70'
                            }`}
                          >
                            {isBookmarked ? (
                              <BookmarkCheck className="w-3.5 h-3.5" />
                            ) : (
                              <Bookmark className="w-3.5 h-3.5" />
                            )}
                          </button>
                        )}

                        {/* 3. Cụm nút Đánh giá GOOD / BAD (UC-09) */}
                        {onToggleThumbsUp && (
                          <button
                            type="button"
                            onClick={() => void handleThumbsUpClick(turn)}
                            disabled={isSubmittingGood}
                            title={
                              feedbackRating === 'GOOD'
                                ? 'Bấm lại để rút đánh giá Tốt'
                                : 'Đánh giá câu trả lời Tốt'
                            }
                            aria-label={
                              feedbackRating === 'GOOD'
                                ? 'Đã đánh giá Tốt'
                                : 'Đánh giá câu trả lời Tốt'
                            }
                            className={`p-1.5 rounded-lg transition-colors cursor-pointer disabled:opacity-50 ${
                              feedbackRating === 'GOOD'
                                ? 'bg-emerald-50 text-emerald-600 hover:bg-emerald-100/80'
                                : 'text-muted hover:text-heading hover:bg-platinum/70'
                            }`}
                          >
                            {isSubmittingGood ? (
                              <Loader2 className="w-3.5 h-3.5 animate-spin" />
                            ) : (
                              <ThumbsUp className="w-3.5 h-3.5" />
                            )}
                          </button>
                        )}

                        {onOpenFeedbackModal && (
                          <button
                            type="button"
                            onClick={() => onOpenFeedbackModal(turn)}
                            title={
                              feedbackRating === 'BAD' && badReasonsCount > 0
                                ? `Đã báo cáo chưa tốt (${badReasonsCount} mã lỗi)`
                                : 'Báo cáo câu trả lời chưa tốt (chọn mã lỗi)'
                            }
                            aria-label="Báo cáo câu trả lời chưa tốt"
                            className={`p-1.5 rounded-lg transition-colors cursor-pointer ${
                              feedbackRating === 'BAD'
                                ? 'bg-red-50 text-red-600 hover:bg-red-100/80'
                                : 'text-muted hover:text-heading hover:bg-platinum/70'
                            }`}
                          >
                            <ThumbsDown className="w-3.5 h-3.5" />
                          </button>
                        )}
                      </>
                    )}

                    {timeStr && (
                      <>
                        {isCompletedOrOutOfScope && (
                          <span aria-hidden="true" className="px-0.5 text-line">
                            ·
                          </span>
                        )}
                        <span>{timeStr}</span>
                      </>
                    )}
                  </div>
                )}
              </div>
            </div>
          </div>
        )
      })}

      {/* Luồng SSE thời gian thực khi đang xử lý câu hỏi */}
      {pendingQuery && (
        <div className="space-y-7">
          <div className="flex items-start justify-end gap-3">
            <div className="max-w-[85%] sm:max-w-[76%] space-y-1.5">
              <div className="flex items-center justify-end gap-1.5 text-xs text-muted px-1">
                <span className="font-medium text-body">{userDisplayName}</span>
                <span>Vừa xong</span>
              </div>

              <div className="rounded-2xl rounded-tr-sm bg-bubble-user border border-bubble-user-line text-heading px-4 py-3 text-[15px] leading-relaxed whitespace-pre-wrap break-words shadow-2xs">
                {pendingQuery}
              </div>
            </div>

            <div
              aria-hidden="true"
              className="w-8 h-8 rounded-full bg-bubble-user text-heading border border-bubble-user-line flex items-center justify-center text-xs font-semibold shrink-0 mt-6"
            >
              {userInitial}
            </div>
          </div>

          <div className="flex items-start justify-start gap-3.5">
            <div
              aria-hidden="true"
              className="w-8 h-8 rounded-xl bg-champagne-light border border-accent/35 text-heading flex items-center justify-center shrink-0 mt-6 shadow-2xs"
            >
              <Bot className="w-4 h-4 text-accent" />
            </div>

            <div className="flex-1 min-w-0 space-y-3">
              <div className="flex flex-wrap items-center gap-x-2 gap-y-1 text-xs text-muted px-1">
                <span className="font-semibold text-heading">Trợ lý Thẩm định AI</span>
              </div>

              <div className="rounded-2xl rounded-tl-sm bg-surface-elevated border border-line px-5 py-4 shadow-sm space-y-3">
                {/* Khối tiến trình gọn nhẹ: luôn chỉ có duy nhất 1 trạng thái đang xoay, không lặp chữ */}
                <div role="status" aria-live="polite" className="space-y-2">
                  {(() => {
                    const timelineRunning =
                      stepsLog.length > 0 &&
                      streamingPhase !== 'streaming_answer' &&
                      streamingPhase !== 'canceling'
                    return (
                      <>
                        <div className="flex items-center justify-between gap-3 text-xs">
                          <div className="flex items-center gap-2 min-w-0">
                            {!timelineRunning && (
                              <Loader2
                                className={`w-3.5 h-3.5 animate-spin shrink-0 ${
                                  streamingPhase === 'canceling' ? 'text-red-600' : 'text-brand'
                                }`}
                              />
                            )}
                            <span
                              className={`truncate ${
                                timelineRunning
                                  ? 'text-[11px] font-medium text-muted'
                                  : 'font-medium text-heading'
                              }`}
                            >
                              {timelineRunning ? 'Đang tra cứu & phân tích' : streamingHeadline}
                            </span>
                          </div>

                          {onCancelTurn && streamingPhase !== 'canceling' && (
                            <button
                              type="button"
                              onClick={onCancelTurn}
                              className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md text-[11px] font-medium border border-line text-muted hover:border-red-200 hover:bg-red-50 hover:text-red-600 transition-colors shrink-0 cursor-pointer"
                            >
                              <Square className="w-2.5 h-2.5 fill-current" />
                              <span>Dừng</span>
                            </button>
                          )}
                        </div>

                        {stepsLog.length > 0 && (
                          <StepTimeline stepsLog={stepsLog} isRunning={timelineRunning} />
                        )}
                      </>
                    )
                  })()}
                </div>

                {/* Nội dung token đang stream theo thời gian thực */}
                {streamingContent && (
                  <div className="pt-2 border-t border-line/60">
                    {renderMarkdownContent(streamingContent)}
                  </div>
                )}
              </div>
            </div>
          </div>
        </div>
      )}

      <div ref={bottomRef} className="h-1" />
    </div>
  )
}
