import { ArrowUp, Loader2, Lock, Sparkles } from 'lucide-react'
import { type FormEvent, type KeyboardEvent, useEffect, useRef, useState } from 'react'

export interface ChatPromptBoxProps {
  disabled?: boolean
  isSubmitting?: boolean
  placeholder: string
  autoFocus?: boolean
  focusTrigger?: unknown
  onSubmit?: (query: string) => void | Promise<void>
}

export function ChatPromptBox({
  disabled = false,
  isSubmitting = false,
  placeholder,
  autoFocus = false,
  focusTrigger,
  onSubmit,
}: ChatPromptBoxProps) {
  const [query, setQuery] = useState('')
  const [submittedNotice, setSubmittedNotice] = useState<string | null>(null)
  const textareaRef = useRef<HTMLTextAreaElement | null>(null)

  const isInputBlocked = disabled || isSubmitting

  useEffect(() => {
    if (!isInputBlocked && autoFocus && textareaRef.current) {
      textareaRef.current.focus()
    }
  }, [isInputBlocked, autoFocus, focusTrigger])

  async function submitQuery() {
    if (isInputBlocked) return
    const trimmed = query.trim()
    if (!trimmed) return

    if (onSubmit) {
      try {
        await onSubmit(trimmed)
        setQuery('')
      } catch {
        // Giữ nguyên nội dung câu hỏi trong ô nhập nếu API lỗi để chuyên viên không mất dữ liệu
      }
    } else {
      setSubmittedNotice(
        `Đã ghi nhận câu hỏi: "${trimmed}". Luồng hội thoại chi tiết (SSE Streaming) sẽ được kết nối ở pha Conversation tiếp theo.`,
      )
      setQuery('')
    }
  }

  function handleFormSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    void submitQuery()
  }

  function handleKeyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === 'Enter' && !event.shiftKey) {
      event.preventDefault()
      void submitQuery()
    }
  }

  const canSend = !isInputBlocked && query.trim().length > 0

  return (
    <div className="w-full space-y-2.5">
      <form
        onSubmit={handleFormSubmit}
        className={`w-full rounded-3xl border transition-all ${disabled
            ? 'bg-surface/85 border-line/90 cursor-not-allowed shadow-2xs'
            : isSubmitting
              ? 'bg-surface-elevated/90 border-line shadow-2xs'
              : 'bg-surface-elevated border-line shadow-xs focus-within:border-brand/60 focus-within:shadow-sm'
          }`}
      >
        <div className="px-4 pt-3.5 pb-2.5 flex items-end gap-3">
          <textarea
            ref={textareaRef}
            rows={2}
            disabled={isInputBlocked}
            value={query}
            onChange={(e) => {
              setQuery(e.target.value)
              if (submittedNotice) setSubmittedNotice(null)
            }}
            onKeyDown={handleKeyDown}
            placeholder={placeholder}
            aria-label={placeholder}
            className={`w-full resize-none bg-transparent text-sm leading-relaxed focus:outline-none ${disabled
                ? 'text-muted placeholder:text-muted/80 cursor-not-allowed'
                : isSubmitting
                  ? 'text-muted placeholder:text-muted/80 cursor-wait'
                  : 'text-heading placeholder:text-muted'
              }`}
          />

          <button
            type="submit"
            disabled={!canSend}
            title={
              disabled
                ? 'Chọn một Workspace để mở khoá trò chuyện'
                : isSubmitting
                  ? 'Đang gửi câu hỏi...'
                  : 'Gửi câu hỏi (Enter)'
            }
            aria-label="Gửi câu hỏi"
            className={`w-9 h-9 rounded-full flex items-center justify-center shrink-0 transition-colors ${canSend
                ? 'bg-brand hover:bg-brand-hover text-brand-foreground cursor-pointer'
                : 'bg-platinum text-muted cursor-not-allowed'
              }`}
          >
            {disabled ? (
              <Lock className="w-4 h-4" />
            ) : isSubmitting ? (
              <Loader2 className="w-4 h-4 animate-spin text-heading" />
            ) : (
              <ArrowUp className="w-4 h-4" />
            )}
          </button>
        </div>

        <div className="px-4 pb-2.5 flex items-center justify-between text-[11px] text-muted">
          <span className="inline-flex items-center gap-1.5">
            {disabled ? (
              <>
                <Lock className="w-3 h-3 text-muted" />
                <span>
                  Vui lòng chọn một Workspace ở thanh bên trái để bắt đầu trò chuyện...
                </span>
              </>
            ) : isSubmitting ? (
              <>
                <Loader2 className="w-3 h-3 animate-spin text-accent" />
                <span>Đang gửi câu hỏi và khởi tạo phản hồi...</span>
              </>
            ) : (
              <>
                <Sparkles className="w-3 h-3 text-accent" />
                <span>Nhấn Enter để gửi, Shift + Enter để xuống dòng</span>
              </>
            )}
          </span>
        </div>
      </form>

      {submittedNotice && !disabled && (
        <div
          role="status"
          className="rounded-2xl border border-earth-sand bg-champagne-light/70 px-4 py-2.5 text-xs text-heading flex items-center justify-between gap-3"
        >
          <span>{submittedNotice}</span>
          <button
            type="button"
            onClick={() => setSubmittedNotice(null)}
            className="text-muted hover:text-heading font-medium shrink-0 cursor-pointer"
          >
            Đóng
          </button>
        </div>
      )}
    </div>
  )
}

