import type { TurnOut, TurnStatus } from '@shared/index'
import { Bot, CheckCircle2, Clock, Loader2, Sparkles, XCircle } from 'lucide-react'
import { type ReactNode, useEffect, useRef } from 'react'

export interface TurnMessageListProps {
  turns: TurnOut[]
  pendingQuery?: string | null
  userDisplayName?: string
  userInitial?: string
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
function renderInlineMarkdown(text: string): ReactNode[] {
  const tokens = text.split(/(\*\*[^*]+\*\*|`[^`]+`)/g)
  return tokens.map((token, idx) => {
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

/**
 * Bộ parser Markdown gọn nhẹ bằng React thuần cho câu trả lời của Trợ lý AI:
 * Hỗ trợ đoạn văn, trích dẫn (blockquote `>`), danh sách (`- ` / `* `) và định dạng inline.
 */
function renderMarkdownContent(content: string): ReactNode {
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

    // 1. Blockquote (`> ...`)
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
              {renderInlineMarkdown(qLine)}
            </p>
          ))}
        </blockquote>,
      )
      continue
    }

    // 2. Unordered list (`- ...` hoặc `* ...`)
    if (/^[-*]\s+/.test(trimmed)) {
      const items: string[] = []
      while (i < lines.length && /^[-*]\s+/.test(lines[i].trim())) {
        items.push(lines[i].trim().replace(/^[-*]\s+/, ''))
        i += 1
      }
      blocks.push(
        <ul key={`list-${i}`} className="list-disc pl-5 space-y-1 text-body">
          {items.map((item, itemIdx) => (
            <li key={itemIdx} className="leading-relaxed">
              {renderInlineMarkdown(item)}
            </li>
          ))}
        </ul>,
      )
      continue
    }

    // 3. Đoạn văn bản thường
    const paragraphLines: string[] = []
    while (
      i < lines.length &&
      lines[i].trim() !== '' &&
      !lines[i].trim().startsWith('>') &&
      !/^[-*]\s+/.test(lines[i].trim())
    ) {
      paragraphLines.push(lines[i])
      i += 1
    }

    blocks.push(
      <p key={`p-${i}`} className="leading-relaxed text-body">
        {paragraphLines.map((line, lIdx) => (
          <span key={lIdx}>
            {lIdx > 0 && <br />}
            {renderInlineMarkdown(line)}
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
    case 'FAILED':
      return {
        label: 'Lỗi xử lý',
        icon: <XCircle className="w-3 h-3 text-red-600" />,
        className: 'text-red-600',
      }
  }
}

export function TurnMessageList({
  turns,
  pendingQuery = null,
  userDisplayName = 'Chuyên viên',
  userInitial = 'A',
}: TurnMessageListProps) {
  const bottomRef = useRef<HTMLDivElement | null>(null)

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth', block: 'end' })
  }, [turns.length, pendingQuery])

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

  return (
    <div className="space-y-6">
      {turns.map((turn) => {
        const timeStr = formatTurnTime(turn.created_at)
        const statusMeta = getTurnStatusMeta(turn.status)

        return (
          <div key={turn.turn_id} className="space-y-4">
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

              <div className="max-w-[88%] sm:max-w-[78%] space-y-1">
                <div className="flex flex-wrap items-center gap-2 text-[11px] text-muted px-1">
                  <span className="font-semibold text-heading">Trợ lý Thẩm định AI</span>
                  <span className="inline-flex items-center gap-1 px-1.5 py-0.5 rounded-md text-[10px] font-semibold bg-champagne-light text-heading border border-accent/40">
                    <Sparkles className="w-2.5 h-2.5 text-accent" />
                    <span>Mô phỏng</span>
                  </span>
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
                    renderMarkdownContent(turn.final_answer)
                  ) : (
                    <p className="text-sm text-muted italic">
                      Chưa có nội dung phản hồi cho lượt trao đổi này.
                    </p>
                  )}
                </div>
              </div>
            </div>
          </div>
        )
      })}

      {/* Optimistic UI khi đang gửi câu hỏi tiếp theo */}
      {pendingQuery && (
        <div className="space-y-4">
          <div className="flex items-start justify-end gap-3">
            <div className="max-w-[85%] sm:max-w-[75%] space-y-1">
              <div className="flex items-center justify-end gap-2 text-[11px] text-muted px-1">
                <span className="font-medium text-body">{userDisplayName}</span>
                <span aria-hidden="true">·</span>
                <span>Đang gửi...</span>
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

            <div className="max-w-[88%] sm:max-w-[78%] space-y-1">
              <div className="flex items-center gap-2 text-[11px] text-muted px-1">
                <span className="font-semibold text-heading">Trợ lý Thẩm định AI</span>
                <span className="inline-flex items-center gap-1 px-1.5 py-0.5 rounded-md text-[10px] font-semibold bg-champagne-light text-heading border border-accent/40">
                  <Sparkles className="w-2.5 h-2.5 text-accent" />
                  <span>Mô phỏng</span>
                </span>
              </div>

              <div className="rounded-2xl rounded-tl-xs bg-surface-elevated border border-line px-4 py-3.5 shadow-2xs flex items-center gap-2.5 text-sm text-muted">
                <Loader2 className="w-4 h-4 animate-spin text-accent shrink-0" />
                <span>Đang suy nghĩ và tổng hợp phản hồi mô phỏng...</span>
              </div>
            </div>
          </div>
        </div>
      )}

      <div ref={bottomRef} className="h-1" />
    </div>
  )
}
