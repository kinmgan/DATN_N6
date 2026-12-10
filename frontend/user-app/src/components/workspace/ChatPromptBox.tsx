import { ArrowUp, Loader2, Lock, Square } from 'lucide-react'
import { type FormEvent, type KeyboardEvent, useEffect, useRef, useState } from 'react'

export interface ChatPromptBoxProps {
  disabled?: boolean
  isSubmitting?: boolean
  statusText?: string | null
  placeholder: string
  autoFocus?: boolean
  focusTrigger?: unknown
  /** Điền sẵn nội dung vào ô nhập mỗi khi `id` thay đổi (vd. trích đoạn từ Tổng quan) */
  prefill?: { id: number; text: string } | null
  onSubmit?: (query: string) => void | Promise<void>
  onCancel?: () => void
}

export function ChatPromptBox({
  disabled = false,
  isSubmitting = false,
  statusText = null,
  placeholder,
  autoFocus = false,
  focusTrigger,
  prefill = null,
  onSubmit,
  onCancel,
}: ChatPromptBoxProps) {
  const [query, setQuery] = useState('')
  const [submittedNotice, setSubmittedNotice] = useState<string | null>(null)
  const textareaRef = useRef<HTMLTextAreaElement | null>(null)
  const [appliedPrefillId, setAppliedPrefillId] = useState<number | null>(null)
  if (prefill && prefill.id !== appliedPrefillId) {
    setAppliedPrefillId(prefill.id)
    setQuery(prefill.text)
  }

  useEffect(() => {
    const el = textareaRef.current
    if (prefill && el) {
      el.focus()
      el.setSelectionRange(el.value.length, el.value.length)
    }
  }, [prefill])

  const isInputBlocked = disabled || isSubmitting

  useEffect(() => {
    if (!isInputBlocked && autoFocus && textareaRef.current) {
      textareaRef.current.focus()
    }
  }, [isInputBlocked, autoFocus, focusTrigger])

  // Tự động co giãn chiều cao ô nhập theo nội dung (tối đa 160px)
  useEffect(() => {
    const el = textareaRef.current
    if (!el) return
    el.style.height = 'auto'
    el.style.height = `${Math.min(el.scrollHeight, 160)}px`
  }, [query])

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
    <div className="w-full space-y-2">
      <form
        onSubmit={handleFormSubmit}
        className={`w-full rounded-2xl border transition-all ${disabled
          ? 'bg-surface/85 border-line/90 cursor-not-allowed shadow-2xs'
          : isSubmitting
            ? 'bg-surface-elevated/95 border-line shadow-sm'
            : 'bg-surface-elevated border-line/90 shadow-md shadow-brand/5 focus-within:border-brand/45 focus-within:shadow-lg focus-within:shadow-brand/8'
          }`}
      >
        <div className="px-4 py-3 flex items-end gap-3">
          <textarea
            ref={textareaRef}
            rows={1}
            disabled={isInputBlocked}
            value={query}
            onChange={(e) => {
              setQuery(e.target.value)
              if (submittedNotice) setSubmittedNotice(null)
            }}
            onKeyDown={handleKeyDown}
            placeholder={placeholder}
            aria-label={placeholder}
            className={`w-full min-h-[28px] max-h-40 resize-none bg-transparent text-[15px] leading-relaxed py-0.5 focus:outline-none ${disabled
              ? 'text-muted placeholder:text-muted/80 cursor-not-allowed'
              : isSubmitting
                ? 'text-muted placeholder:text-muted/80 cursor-wait'
                : 'text-heading placeholder:text-muted'
              }`}
          />

          {isSubmitting && onCancel ? (
            <button
              type="button"
              onClick={onCancel}
              title="Dừng phản hồi"
              aria-label="Dừng phản hồi"
              className="w-9 h-9 rounded-xl flex items-center justify-center shrink-0 transition-colors bg-red-600 hover:bg-red-700 text-white cursor-pointer shadow-2xs"
            >
              <Square className="w-3.5 h-3.5 fill-current" />
            </button>
          ) : (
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
              className={`w-9 h-9 rounded-xl flex items-center justify-center shrink-0 transition-colors ${canSend
                ? 'bg-accent text-accent-foreground hover:bg-accent-hover cursor-pointer shadow-2xs'
                : 'bg-platinum/80 text-muted cursor-not-allowed'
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
          )}
        </div>

        {(disabled || isSubmitting) && (
          <div className="px-4 pb-2.5 pt-0.5 flex items-center justify-between gap-2 text-xs text-muted border-t border-line/40">
            <span className="inline-flex items-center gap-1.5 min-w-0">
              {disabled ? (
                <>
                  <Lock className="w-3 h-3 text-muted shrink-0" />
                  <span className="truncate">
                    Vui lòng chọn một Workspace ở thanh bên trái để bắt đầu trò chuyện...
                  </span>
                </>
              ) : (
                <>
                  <Loader2 className="w-3 h-3 animate-spin text-accent shrink-0" />
                  <span className="truncate">
                    {statusText || 'Đang gửi câu hỏi và khởi tạo phản hồi...'}
                  </span>
                </>
              )}
            </span>

            {isSubmitting && onCancel && (
              <button
                type="button"
                onClick={onCancel}
                className="text-xs font-medium text-red-600 hover:text-red-700 hover:underline shrink-0 cursor-pointer"
              >
                Dừng phản hồi
              </button>
            )}
          </div>
        )}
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


