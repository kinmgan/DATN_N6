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
  Brain,
  Check,
  CheckCircle2,
  Clock,
  Compass,
  Copy,
  Loader2,
  MessageCircle,
  Search,
  ShieldAlert,
  Sparkles,
  Square,
  StickyNote,
  ThumbsDown,
  ThumbsUp,
  Wrench,
  XCircle,
} from 'lucide-react'
import { type ReactNode, useEffect, useRef, useState } from 'react'
import { buildNumberedCitations } from '@/components/investigation/citationUtils'
import { EvidenceCitationPanel } from '@/components/investigation/EvidenceCitationPanel'

export interface TurnMessageListProps {
  turns: TurnOut[]
  pendingQuery?: string | null
  streamingPhase?: TurnStreamingPhase
  statusMessage?: string | null
  streamingContent?: string
  activeIntent?: IntentLabel | null
  activeRunId?: string | null
  activeStep?: number
  activeToolName?: string | null
  stepsLog?: AgentStepLogItem[]
  onCancelTurn?: () => void
  onOpenBookmarkModal?: (turn: TurnOut) => void
  onToggleThumbsUp?: (turn: TurnOut) => Promise<void> | void
  onOpenFeedbackModal?: (turn: TurnOut) => void
  highlightedTurnId?: string | null
  userDisplayName?: string
  userInitial?: string
  onSelectCitation?: (citation: EnrichedCitationOut) => void
}

interface CitationRenderContext {
  byNumber: Map<number, EnrichedCitationOut>
  onSelect: (citation: EnrichedCitationOut) => void
}

function formatTurnTime(isoDate: string): string {
  const date = new Date(isoDate)
  if (Number.isNaN(date.getTime())) return ''
  const hours = String(date.getHours()).padStart(2, '0')
  const minutes = String(date.getMinutes()).padStart(2, '0')
  return `${hours}:${minutes}`
}

/**
 * Render inline formatting (**bold** và `code`) an toàn XSS bằng React nodes thuần
 */
function renderInlineMarkdown(text: string, cites?: CitationRenderContext): ReactNode[] {
  const tokens = text.split(/(\*\*[^*]+\*\*|`[^`]+`|\[\d+\])/g)
  return tokens.map((token, idx) => {
    const citeMatch = token.match(/^\[(\d+)\]$/)
    if (citeMatch && cites) {
      const citation = cites.byNumber.get(Number(citeMatch[1]))
      if (citation) {
        return (
          <button
            key={idx}
            type="button"
            onClick={() => cites.onSelect(citation)}
            title={citation.quote_snippet}
            className="mx-0.5 align-baseline rounded bg-champagne-light px-1 text-[11px] font-semibold text-accent hover:underline cursor-pointer"
          >
            {token}
          </button>
        )
      }
    }
    if (token.startsWith('**') && token.endsWith('**') && token.length > 4) {
      return (
        <strong key={idx} className="font-semibold text-heading">
          {token.slice(2, -2)}
        </strong>
      )
    }
    if (token.startsWith('`') && token.endsWith('`') && token.length > 2) {
      return (
        <code
          key={idx}
          className="px-1.5 py-0.5 rounded-md bg-surface border border-line/80 font-mono text-xs text-heading"
        >
          {token.slice(1, -1)}
        </code>
      )
    }
    return token
  })
}

function isMarkdownTableSeparator(line: string): boolean {
  const trimmed = line.trim()
  if (!trimmed.includes('|') || !trimmed.includes('-')) return false
  const cleaned = trimmed.replace(/^\|/, '').replace(/\|$/, '')
  const cells = cleaned.split('|').map((c) => c.trim())
  return cells.length > 0 && cells.every((c) => /^:?-{2,}:?$/.test(c))
}

function parseMarkdownTableCells(line: string): string[] {
  const trimmed = line.trim().replace(/^\|/, '').replace(/\|$/, '')
  return trimmed.split('|').map((cell) => cell.trim())
}

function isBlockStartLine(lines: string[], idx: number): boolean {
  const trimmed = lines[idx].trim()
  if (!trimmed) return true
  if (trimmed.startsWith('>')) return true
  if (/^#{1,4}\s+/.test(trimmed)) return true
  if (/^[-*]\s+/.test(trimmed)) return true
  if (/^\d+\.\s+/.test(trimmed)) return true
  if (
    trimmed.includes('|') &&
    idx + 1 < lines.length &&
    isMarkdownTableSeparator(lines[idx + 1])
  ) {
    return true
  }
  return false
}

/**
 * Bộ parser Markdown gọn nhẹ bằng React thuần cho câu trả lời của Trợ lý AI:
 * Hỗ trợ bảng (Markdown Table), tiêu đề (`#`..`####`), trích dẫn (`>`),
 * danh sách không thứ tự (`- ` / `* `), danh sách có thứ tự (`1. `) và định dạng inline.
 */
function renderMarkdownContent(content: string, cites?: CitationRenderContext): ReactNode {
  const lines = content.split(/\r?\n/)
  const blocks: ReactNode[] = []

  let i = 0
  while (i < lines.length) {
    const rawLine = lines[i]
    const trimmed = rawLine.trim()

    if (!trimmed) {
      i += 1
      continue
    }

    // 1. Markdown Table (`| Col 1 | Col 2 |` kèm dòng phân cách `| --- | --- |`)
    if (
      trimmed.includes('|') &&
      i + 1 < lines.length &&
      isMarkdownTableSeparator(lines[i + 1])
    ) {
      const headers = parseMarkdownTableCells(lines[i])
      i += 2
      const rows: string[][] = []
      while (
        i < lines.length &&
        lines[i].trim() !== '' &&
        lines[i].trim().includes('|')
      ) {
        if (!isMarkdownTableSeparator(lines[i])) {
          rows.push(parseMarkdownTableCells(lines[i]))
        }
        i += 1
      }

      blocks.push(
        <div
          key={`table-${i}`}
          className="overflow-x-auto my-2 rounded-xl border border-line bg-surface/40"
        >
          <table className="w-full text-xs sm:text-sm border-collapse">
            <thead>
              <tr className="bg-platinum/60 border-b border-line text-left">
                {headers.map((header, hIdx) => (
                  <th
                    key={hIdx}
                    className="px-3 py-2 font-semibold text-heading whitespace-nowrap"
                  >
                    {renderInlineMarkdown(header, cites)}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-line/60">
              {rows.map((row, rIdx) => (
                <tr
                  key={rIdx}
                  className="hover:bg-surface/80 transition-colors"
                >
                  {headers.map((_, cIdx) => (
                    <td
                      key={cIdx}
                      className="px-3 py-2 text-body align-top leading-relaxed"
                    >
                      {renderInlineMarkdown(row[cIdx] ?? '', cites)}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>,
      )
      continue
    }

    // 2. Markdown Headings (`#`, `##`, `###`, `####`)
    const headingMatch = trimmed.match(/^(#{1,4})\s+(.+)$/)
    if (headingMatch) {
      const level = headingMatch[1].length
      const headingText = headingMatch[2]
      const headingClass =
        level <= 2
          ? 'text-base font-semibold text-heading pt-1'
          : 'text-sm font-semibold text-heading pt-0.5'
      blocks.push(
        <div key={`heading-${i}`} className={headingClass}>
          {renderInlineMarkdown(headingText, cites)}
        </div>,
      )
      i += 1
      continue
    }

    // 3. Blockquote (`> ...`)
    if (trimmed.startsWith('>')) {
      const quoteLines: string[] = []
      while (i < lines.length && lines[i].trim().startsWith('>')) {
        quoteLines.push(lines[i].trim().replace(/^>\s?/, ''))
        i += 1
      }
      blocks.push(
        <blockquote
          key={`quote-${i}`}
          className="border-l-3 border-accent bg-champagne-light/50 px-3.5 py-2 rounded-r-xl text-heading italic space-y-1"
        >
          {quoteLines.map((qLine, qIdx) => (
            <p key={qIdx} className="leading-relaxed">
              {renderInlineMarkdown(qLine, cites)}
            </p>
          ))}
        </blockquote>,
      )
      continue
    }

    // 4. Unordered list (`- ...` hoặc `* ...`)
    if (/^[-*]\s+/.test(trimmed)) {
      const items: string[] = []
      while (i < lines.length && /^[-*]\s+/.test(lines[i].trim())) {
        items.push(lines[i].trim().replace(/^[-*]\s+/, ''))
        i += 1
      }
      blocks.push(
        <ul key={`ulist-${i}`} className="list-disc pl-5 space-y-1 text-body">
          {items.map((item, itemIdx) => (
            <li key={itemIdx} className="leading-relaxed">
              {renderInlineMarkdown(item, cites)}
            </li>
          ))}
        </ul>,
      )
      continue
    }

    // 5. Ordered list (`1. ...`, `2. ...`)
    if (/^\d+\.\s+/.test(trimmed)) {
      const items: string[] = []
      while (i < lines.length && /^\d+\.\s+/.test(lines[i].trim())) {
        items.push(lines[i].trim().replace(/^\d+\.\s+/, ''))
        i += 1
      }
      blocks.push(
        <ol key={`olist-${i}`} className="list-decimal pl-5 space-y-1 text-body">
          {items.map((item, itemIdx) => (
            <li key={itemIdx} className="leading-relaxed">
              {renderInlineMarkdown(item, cites)}
            </li>
          ))}
        </ol>,
      )
      continue
    }

    // 6. Đoạn văn bản thường
    const paragraphLines: string[] = [lines[i]]
    i += 1
    while (i < lines.length && !isBlockStartLine(lines, i)) {
      paragraphLines.push(lines[i])
      i += 1
    }

    blocks.push(
      <p key={`p-${i}`} className="leading-relaxed text-body">
        {paragraphLines.map((line, lIdx) => (
          <span key={lIdx}>
            {lIdx > 0 && <br />}
            {renderInlineMarkdown(line, cites)}
          </span>
        ))}
      </p>,
    )
  }

  return <div className="space-y-2.5 text-sm">{blocks}</div>
}

function getTurnStatusMeta(status: TurnStatus): {
  label: string
  icon: ReactNode
  className: string
} {
  switch (status) {
    case 'COMPLETED':
      return {
        label: 'Hoàn tất',
        icon: <CheckCircle2 className="w-3 h-3 text-emerald-600" />,
        className: 'text-muted',
      }
    case 'RECEIVED':
    case 'PROCESSING':
      return {
        label: 'Đang xử lý',
        icon: <Loader2 className="w-3 h-3 animate-spin text-accent" />,
        className: 'text-accent',
      }
    case 'OUT_OF_SCOPE':
      return {
        label: 'Ngoài phạm vi',
        icon: <Clock className="w-3 h-3 text-muted" />,
        className: 'text-muted',
      }
    case 'CANCELED':
      return {
        label: 'Đã hủy',
        icon: <Ban className="w-3 h-3 text-amber-600" />,
        className: 'text-amber-700 font-medium',
      }
    case 'FAILED':
      return {
        label: 'Lỗi xử lý',
        icon: <XCircle className="w-3 h-3 text-red-600" />,
        className: 'text-red-600',
      }
  }
}

function getTurnModeBadge(turn: TurnOut): {
  label: string
  icon: ReactNode
  className: string
} {
  if (turn.investigation_run_id !== null) {
    const stepsCount = turn.iteration_steps
    const label =
      typeof stepsCount === 'number' && stepsCount > 0
        ? `Điều tra AI (${stepsCount} bước)`
        : 'Điều tra AI'
    return {
      label,
      icon: <Brain className="w-2.5 h-2.5 text-accent" />,
      className: 'bg-champagne-light text-heading border-accent/40',
    }
  }
  if (turn.status === 'OUT_OF_SCOPE') {
    return {
      label: 'Ngoài phạm vi',
      icon: <ShieldAlert className="w-2.5 h-2.5 text-muted" />,
      className: 'bg-surface text-muted border-line',
    }
  }
  return {
    label: 'Phản hồi nhanh',
    icon: <MessageCircle className="w-2.5 h-2.5 text-accent" />,
    className: 'bg-champagne-light/70 text-heading border-line',
  }
}

function getTerminationBadge(
  reason?: TerminationReason | string | null,
): {
  label: string
  icon: ReactNode
  className: string
} | null {
  if (!reason) return null

  switch (reason) {
    case 'GOAL_REACHED':
      return {
        label: 'Đủ bằng chứng',
        icon: <CheckCircle2 className="w-2.5 h-2.5 text-emerald-600" />,
        className: 'bg-emerald-50 text-emerald-800 border-emerald-200',
      }
    case 'ANSWERED_FROM_CONTEXT':
      return {
        label: 'Trả lời từ ngữ cảnh',
        icon: <Sparkles className="w-2.5 h-2.5 text-accent" />,
        className: 'bg-surface text-body border-line',
      }
    case 'INSUFFICIENT_EVIDENCE':
      return {
        label: 'Thiếu căn cứ',
        icon: <AlertTriangle className="w-2.5 h-2.5 text-amber-600" />,
        className: 'bg-amber-50 text-amber-800 border-amber-200',
      }
    case 'MAX_STEPS_EXCEEDED':
    case 'MAX_STEPS_REACHED':
    case 'TOOL_CALL_LIMIT_REACHED':
    case 'TIMEOUT':
    case 'TIMEOUT_REACHED':
      return {
        label: 'Chạm giới hạn bước',
        icon: <Clock className="w-2.5 h-2.5 text-amber-600" />,
        className: 'bg-amber-50 text-amber-800 border-amber-200',
      }
    case 'EXTERNAL_SOURCE_ERROR':
      return {
        label: 'Lỗi nguồn tra cứu',
        icon: <AlertTriangle className="w-2.5 h-2.5 text-amber-600" />,
        className: 'bg-amber-50 text-amber-800 border-amber-200',
      }
    default:
      return null
  }
}

function getStreamingModeBadge(
  activeIntent: IntentLabel | null,
  activeRunId: string | null,
  activeStep: number,
): {
  label: string
  icon: ReactNode
  className: string
} {
  if (activeRunId || activeIntent === 'INVESTIGATE') {
    const label =
      activeStep > 0 ? `Điều tra AI (Bước ${activeStep})` : 'Điều tra AI'
    return {
      label,
      icon: <Brain className="w-2.5 h-2.5 text-accent" />,
      className: 'bg-champagne-light text-heading border-accent/40',
    }
  }
  if (activeIntent === 'OUT_OF_SCOPE') {
    return {
      label: 'Ngoài phạm vi',
      icon: <ShieldAlert className="w-2.5 h-2.5 text-muted" />,
      className: 'bg-surface text-muted border-line',
    }
  }
  if (activeIntent === 'CHITCHAT') {
    return {
      label: 'Phản hồi nhanh',
      icon: <MessageCircle className="w-2.5 h-2.5 text-accent" />,
      className: 'bg-champagne-light/70 text-heading border-line',
    }
  }
  return {
    label: 'Đang điều hướng',
    icon: <Compass className="w-2.5 h-2.5 text-accent" />,
    className: 'bg-surface text-heading border-line',
  }
}

function getStreamingPhaseMeta(
  phase: TurnStreamingPhase,
  statusMessage: string | null,
  activeStep: number,
  activeToolName: string | null,
): {
  stepLabel: string
  message: string
  icon: ReactNode
} {
  switch (phase) {
    case 'receiving':
      return {
        stepLabel: 'Tiếp nhận',
        message: statusMessage || 'Đang tiếp nhận câu hỏi...',
        icon: <Loader2 className="w-3.5 h-3.5 animate-spin text-accent shrink-0" />,
      }
    case 'intent_routing':
      return {
        stepLabel: 'Điều hướng Intent',
        message:
          statusMessage || 'Đang phân tích ý định câu hỏi và điều hướng...',
        icon: <Compass className="w-3.5 h-3.5 animate-pulse text-accent shrink-0" />,
      }
    case 'run_starting':
      return {
        stepLabel: 'Khởi tạo điều tra',
        message:
          statusMessage ||
          'Đã khởi tạo phiên điều tra. Đang chuẩn bị ngữ cảnh...',
        icon: <Search className="w-3.5 h-3.5 animate-pulse text-accent shrink-0" />,
      }
    case 'thinking_step_0':
      return {
        stepLabel: 'Bước 0 · Suy luận AI',
        message:
          statusMessage ||
          'Bước 0: Đang suy luận và phân tích yêu cầu với mô hình AI...',
        icon: <Brain className="w-3.5 h-3.5 animate-pulse text-accent shrink-0" />,
      }
    case 'thinking_step':
      return {
        stepLabel: `Bước ${activeStep} · Suy luận AI`,
        message:
          statusMessage ||
          `Bước ${activeStep}: Đang suy luận tiếp theo với mô hình AI...`,
        icon: <Brain className="w-3.5 h-3.5 animate-pulse text-accent shrink-0" />,
      }
    case 'tool_execution':
      return {
        stepLabel: activeToolName
          ? `Bước ${activeStep} · Công cụ ${activeToolName}`
          : `Bước ${activeStep} · Tra cứu công cụ`,
        message:
          statusMessage ||
          `Bước ${activeStep}: Đang thực thi công cụ truy vấn dữ liệu thẩm định...`,
        icon: <Wrench className="w-3.5 h-3.5 animate-spin text-accent shrink-0" />,
      }
    case 'force_final_synthesis':
      return {
        stepLabel: `Bước ${activeStep} · Tổng hợp kết luận`,
        message:
          statusMessage ||
          'Đang tổng hợp toàn bộ bằng chứng để đưa ra kết luận cuối cùng...',
        icon: <Sparkles className="w-3.5 h-3.5 animate-pulse text-accent shrink-0" />,
      }
    case 'streaming_answer':
      return {
        stepLabel: 'Đang trả lời',
        message: statusMessage || 'Đang xuất phản hồi từ mô hình...',
        icon: <Sparkles className="w-3.5 h-3.5 animate-pulse text-accent shrink-0" />,
      }
    case 'canceling':
      return {
        stepLabel: 'Đang hủy',
        message: statusMessage || 'Đang dừng phản hồi theo yêu cầu...',
        icon: <Loader2 className="w-3.5 h-3.5 animate-spin text-red-600 shrink-0" />,
      }
    case 'idle':
    default:
      return {
        stepLabel: 'Đang xử lý',
        message: statusMessage || 'Đang xử lý yêu cầu...',
        icon: <Loader2 className="w-3.5 h-3.5 animate-spin text-accent shrink-0" />,
      }
  }
}

export function TurnMessageList({
  turns,
  pendingQuery = null,
  streamingPhase = 'idle',
  statusMessage = null,
  streamingContent = '',
  activeIntent = null,
  activeRunId = null,
  activeStep = 0,
  activeToolName = null,
  stepsLog = [],
  onCancelTurn,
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

  const streamingBadge = getStreamingModeBadge(
    activeIntent,
    activeRunId,
    activeStep,
  )
  const phaseMeta = getStreamingPhaseMeta(
    streamingPhase,
    statusMessage,
    activeStep,
    activeToolName,
  )

  return (
    <div className="space-y-6">
      {turns.map((turn) => {
        const timeStr = formatTurnTime(turn.created_at)
        const statusMeta = getTurnStatusMeta(turn.status)
        const modeBadge = getTurnModeBadge(turn)
        const terminationBadge =
          turn.investigation_run_id !== null
            ? getTerminationBadge(turn.termination_reason)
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
        const citeCtx: CitationRenderContext | undefined = onSelectCitation
          ? {
              byNumber: new Map(
                buildNumberedCitations(evidences).map((n) => [n.number, n.citation]),
              ),
              onSelect: onSelectCitation,
            }
          : undefined

        return (
          <div
            key={turn.turn_id}
            id={`turn-${turn.turn_id}`}
            className={`space-y-4 rounded-2xl transition-all duration-300 ${
              isHighlighted
                ? 'p-3 -mx-3 ring-2 ring-accent/60 bg-champagne-light/25'
                : ''
            }`}
          >
            {/* 1. Bong bóng Chuyên viên (User) - Căn phải */}
            <div className="flex items-start justify-end gap-3">
              <div className="max-w-[85%] sm:max-w-[75%] space-y-1">
                <div className="flex items-center justify-end gap-2 text-[11px] text-muted px-1">
                  <span className="font-medium text-body">{userDisplayName}</span>
                  {timeStr && (
                    <>
                      <span aria-hidden="true">·</span>
                      <span>{timeStr}</span>
                    </>
                  )}
                </div>

                <div className="rounded-2xl rounded-tr-xs bg-brand text-brand-foreground px-4 py-3 text-sm leading-relaxed shadow-2xs whitespace-pre-wrap break-words">
                  {turn.user_query}
                </div>
              </div>

              <div
                aria-hidden="true"
                className="w-8 h-8 rounded-full bg-brand text-brand-foreground border border-line/40 flex items-center justify-center text-xs font-semibold shrink-0 mt-5"
              >
                {userInitial}
              </div>
            </div>

            {/* 2. Bong bóng Trợ lý AI (Assistant) - Căn trái */}
            <div className="flex items-start justify-start gap-3">
              <div
                aria-hidden="true"
                className="w-8 h-8 rounded-xl bg-champagne-light border border-accent/40 text-heading flex items-center justify-center shrink-0 mt-5 shadow-2xs"
              >
                <Bot className="w-4 h-4 text-accent" />
              </div>

              <div className="max-w-[88%] sm:max-w-[78%] space-y-1.5">
                <div className="flex flex-wrap items-center gap-2 text-[11px] text-muted px-1">
                  <span className="font-semibold text-heading">Trợ lý Thẩm định AI</span>
                  <span
                    className={`inline-flex items-center gap-1 px-1.5 py-0.5 rounded-md text-[10px] font-semibold border ${modeBadge.className}`}
                  >
                    {modeBadge.icon}
                    <span>{modeBadge.label}</span>
                  </span>
                  {terminationBadge && (
                    <span
                      className={`inline-flex items-center gap-1 px-1.5 py-0.5 rounded-md text-[10px] font-semibold border ${terminationBadge.className}`}
                    >
                      {terminationBadge.icon}
                      <span>{terminationBadge.label}</span>
                    </span>
                  )}
                  <span className={`inline-flex items-center gap-1 ${statusMeta.className}`}>
                    {statusMeta.icon}
                    <span>{statusMeta.label}</span>
                  </span>
                  {timeStr && (
                    <>
                      <span aria-hidden="true">·</span>
                      <span>{timeStr}</span>
                    </>
                  )}
                </div>

                <div className="rounded-2xl rounded-tl-xs bg-surface-elevated border border-line px-4 py-3.5 shadow-2xs">
                  {turn.final_answer ? (
                    renderMarkdownContent(turn.final_answer, citeCtx)
                  ) : (
                    <p className="text-sm text-muted italic">
                      Chưa có nội dung phản hồi cho lượt trao đổi này.
                    </p>
                  )}
                </div>

                {/* Khối trích dẫn & bằng chứng (UC-07) */}
                {evidences.length > 0 && onSelectCitation && (
                  <EvidenceCitationPanel
                    evidences={evidences}
                    onSelectCitation={onSelectCitation}
                  />
                )}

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

                {/* Thanh công cụ lượt hỏi đáp (Turn Action Bar) - Chỉ hiển thị khi COMPLETED hoặc OUT_OF_SCOPE */}
                {isCompletedOrOutOfScope && (
                  <div className="flex flex-wrap items-center gap-1.5 pt-0.5 px-0.5">
                    {/* 1. Nút Sao chép */}
                    <button
                      type="button"
                      onClick={() => void handleCopyAnswer(turn.turn_id, turn.final_answer)}
                      disabled={!turn.final_answer}
                      title="Sao chép nội dung trả lời"
                      className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg text-[11px] font-medium border transition-colors cursor-pointer disabled:opacity-40 ${
                        isCopied
                          ? 'bg-emerald-50 text-emerald-700 border-emerald-300'
                          : 'bg-surface/80 text-muted border-line/80 hover:text-heading hover:bg-surface'
                      }`}
                    >
                      {isCopied ? (
                        <>
                          <Check className="w-3 h-3 text-emerald-600" />
                          <span>Đã chép</span>
                        </>
                      ) : (
                        <>
                          <Copy className="w-3 h-3" />
                          <span>Sao chép</span>
                        </>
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
                        className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg text-[11px] font-medium border transition-colors cursor-pointer ${
                          isBookmarked
                            ? 'bg-amber-50 text-amber-800 border-amber-300 hover:bg-amber-100/80'
                            : 'bg-surface/80 text-muted border-line/80 hover:text-heading hover:bg-surface'
                        }`}
                      >
                        {isBookmarked ? (
                          <>
                            <BookmarkCheck className="w-3 h-3 text-amber-600" />
                            <span>Đã đánh dấu</span>
                          </>
                        ) : (
                          <>
                            <Bookmark className="w-3 h-3" />
                            <span>Lưu đánh dấu</span>
                          </>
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
                        className={`inline-flex items-center gap-1 px-2.5 py-1 rounded-lg text-[11px] font-medium border transition-colors cursor-pointer disabled:opacity-50 ${
                          feedbackRating === 'GOOD'
                            ? 'bg-emerald-50 text-emerald-700 border-emerald-300 hover:bg-emerald-100/80'
                            : 'bg-surface/80 text-muted border-line/80 hover:text-heading hover:bg-surface'
                        }`}
                      >
                        {isSubmittingGood ? (
                          <Loader2 className="w-3 h-3 animate-spin" />
                        ) : (
                          <ThumbsUp className="w-3 h-3" />
                        )}
                        <span>Tốt</span>
                      </button>
                    )}

                    {onOpenFeedbackModal && (
                      <button
                        type="button"
                        onClick={() => onOpenFeedbackModal(turn)}
                        title="Báo cáo câu trả lời chưa tốt (chọn mã lỗi)"
                        className={`inline-flex items-center gap-1 px-2.5 py-1 rounded-lg text-[11px] font-medium border transition-colors cursor-pointer ${
                          feedbackRating === 'BAD'
                            ? 'bg-red-50 text-red-700 border-red-300 hover:bg-red-100/80'
                            : 'bg-surface/80 text-muted border-line/80 hover:text-heading hover:bg-surface'
                        }`}
                      >
                        <ThumbsDown className="w-3 h-3" />
                        <span>
                          {feedbackRating === 'BAD' && badReasonsCount > 0
                            ? `Chưa tốt (${badReasonsCount} mã lỗi)`
                            : 'Chưa tốt'}
                        </span>
                      </button>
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
        <div className="space-y-4">
          <div className="flex items-start justify-end gap-3">
            <div className="max-w-[85%] sm:max-w-[75%] space-y-1">
              <div className="flex items-center justify-end gap-2 text-[11px] text-muted px-1">
                <span className="font-medium text-body">{userDisplayName}</span>
                <span aria-hidden="true">·</span>
                <span>Vừa xong</span>
              </div>

              <div className="rounded-2xl rounded-tr-xs bg-brand/90 text-brand-foreground px-4 py-3 text-sm leading-relaxed shadow-2xs whitespace-pre-wrap break-words">
                {pendingQuery}
              </div>
            </div>

            <div
              aria-hidden="true"
              className="w-8 h-8 rounded-full bg-brand text-brand-foreground border border-line/40 flex items-center justify-center text-xs font-semibold shrink-0 mt-5"
            >
              {userInitial}
            </div>
          </div>

          <div className="flex items-start justify-start gap-3">
            <div
              aria-hidden="true"
              className="w-8 h-8 rounded-xl bg-champagne-light border border-accent/40 text-heading flex items-center justify-center shrink-0 mt-5 shadow-2xs"
            >
              <Bot className="w-4 h-4 text-accent" />
            </div>

            <div className="max-w-[88%] sm:max-w-[78%] w-full space-y-1.5">
              <div className="flex flex-wrap items-center gap-2 text-[11px] text-muted px-1">
                <span className="font-semibold text-heading">Trợ lý Thẩm định AI</span>
                <span
                  className={`inline-flex items-center gap-1 px-1.5 py-0.5 rounded-md text-[10px] font-semibold border ${streamingBadge.className}`}
                >
                  {streamingBadge.icon}
                  <span>{streamingBadge.label}</span>
                </span>
              </div>

              <div className="rounded-2xl rounded-tl-xs bg-surface-elevated border border-line px-4 py-3.5 shadow-2xs space-y-3">
                {/* Thanh Trạng thái Tiến trình Động (Dynamic Progress Pill) */}
                <div
                  role="status"
                  aria-live="polite"
                  className="flex items-center justify-between gap-3 rounded-xl bg-champagne-light/60 border border-accent/30 px-3 py-2 text-xs text-heading"
                >
                  <div className="flex items-center gap-2 min-w-0">
                    {phaseMeta.icon}
                    <span className="font-semibold shrink-0">
                      [{phaseMeta.stepLabel}]
                    </span>
                    <span className="text-body truncate">{phaseMeta.message}</span>
                  </div>

                  {onCancelTurn && streamingPhase !== 'canceling' && (
                    <button
                      type="button"
                      onClick={onCancelTurn}
                      className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md text-[11px] font-medium bg-white/90 border border-red-200 text-red-600 hover:bg-red-50 transition-colors shrink-0 cursor-pointer"
                    >
                      <Square className="w-2.5 h-2.5 fill-current" />
                      <span>Dừng</span>
                    </button>
                  )}
                </div>

                {/* Timeline Chuỗi Hành động ReAct Đa bước (stepsLog) */}
                {stepsLog.length > 0 && (
                  <div className="rounded-xl border border-line/80 bg-surface/60 px-3 py-2.5 space-y-1.5">
                    <div className="text-[11px] font-semibold text-muted uppercase tracking-wider">
                      Tiến trình suy luận & tra cứu ReAct ({stepsLog.length} bước)
                    </div>
                    <ol className="space-y-1.5">
                      {stepsLog.map((item, idx) => {
                        const isLatestStep =
                          idx === stepsLog.length - 1 &&
                          streamingPhase !== 'streaming_answer'
                        return (
                          <li
                            key={`${item.step}-${item.phase}-${idx}`}
                            className="flex items-start gap-2 text-xs"
                          >
                            {isLatestStep ? (
                              item.phase === 'tool_execution' ? (
                                <Wrench className="w-3.5 h-3.5 mt-0.5 text-accent animate-spin shrink-0" />
                              ) : (
                                <Brain className="w-3.5 h-3.5 mt-0.5 text-accent animate-pulse shrink-0" />
                              )
                            ) : (
                              <CheckCircle2 className="w-3.5 h-3.5 mt-0.5 text-emerald-600 shrink-0" />
                            )}
                            <div className="min-w-0 flex-1 flex flex-wrap items-center gap-1.5">
                              <span
                                className={
                                  isLatestStep
                                    ? 'font-medium text-heading'
                                    : 'text-body'
                                }
                              >
                                {item.message}
                              </span>
                              {item.tool && (
                                <code className="px-1.5 py-0.5 rounded bg-surface-elevated border border-line font-mono text-[10px] text-heading">
                                  {item.tool}
                                </code>
                              )}
                            </div>
                          </li>
                        )
                      })}
                    </ol>
                  </div>
                )}

                {/* Nội dung token đang stream theo thời gian thực */}
                {streamingContent && (
                  <div className="pt-0.5">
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
