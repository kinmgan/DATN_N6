import { AlertCircle, Bookmark, BookmarkCheck, Loader2, Trash2, X } from 'lucide-react'
import { type FormEvent, useEffect, useRef, useState } from 'react'
import { getErrorMessage } from '@/lib/api-client'

export interface BookmarkModalTarget {
  turnId: string
  threadId: string
  userQuery: string
  finalAnswer?: string | null
  existingNote?: string | null
  isBookmarked: boolean
}

export interface BookmarkModalProps {
  isOpen: boolean
  target: BookmarkModalTarget | null
  onClose: () => void
  onSave: (note: string | null) => Promise<void>
  onRemove?: () => Promise<void>
}

const MAX_NOTE_LENGTH = 5000

export function BookmarkModal({
  isOpen,
  target,
  onClose,
  onSave,
  onRemove,
}: BookmarkModalProps) {
  const [note, setNote] = useState('')
  const [isSaving, setIsSaving] = useState(false)
  const [isRemoving, setIsRemoving] = useState(false)
  const [errorMessage, setErrorMessage] = useState<string | null>(null)
  const textareaRef = useRef<HTMLTextAreaElement | null>(null)

  useEffect(() => {
    if (isOpen && target) {
      setNote(target.existingNote ?? '')
      setErrorMessage(null)
      setIsSaving(false)
      setIsRemoving(false)
      const timer = window.setTimeout(() => {
        textareaRef.current?.focus()
      }, 30)
      return () => window.clearTimeout(timer)
    }
  }, [isOpen, target])

  useEffect(() => {
    if (!isOpen) return

    function handleKeyDown(ev: KeyboardEvent) {
      if (ev.key === 'Escape' && !isSaving && !isRemoving) {
        onClose()
      }
    }

    window.addEventListener('keydown', handleKeyDown)
    return () => window.removeEventListener('keydown', handleKeyDown)
  }, [isOpen, isSaving, isRemoving, onClose])

  if (!isOpen || !target) {
    return null
  }

  const isBusy = isSaving || isRemoving

  async function handleSubmit(ev: FormEvent) {
    ev.preventDefault()
    if (isBusy) return

    setIsSaving(true)
    setErrorMessage(null)
    try {
      const cleaned = note.trim() ? note.trim() : null
      await onSave(cleaned)
      onClose()
    } catch (error) {
      setErrorMessage(getErrorMessage(error, 'Không thể lưu đánh dấu. Vui lòng thử lại.'))
      setIsSaving(false)
    }
  }

  async function handleRemove() {
    if (!onRemove || isBusy) return

    setIsRemoving(true)
    setErrorMessage(null)
    try {
      await onRemove()
      onClose()
    } catch (error) {
      setErrorMessage(getErrorMessage(error, 'Không thể gỡ đánh dấu. Vui lòng thử lại.'))
      setIsRemoving(false)
    }
  }

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="bookmark-modal-title"
      className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-heading/45 backdrop-blur-xs"
      onClick={(ev) => {
        if (ev.target === ev.currentTarget && !isBusy) {
          onClose()
        }
      }}
    >
      <div className="w-full max-w-lg rounded-2xl bg-surface-elevated border border-line shadow-xl overflow-hidden">
        {/* Header */}
        <div className="flex items-center justify-between gap-3 px-5 py-4 border-b border-line/80 bg-surface/60">
          <div className="flex items-center gap-2.5 min-w-0">
            <div className="w-8 h-8 rounded-xl bg-champagne-light border border-accent/40 flex items-center justify-center text-accent shrink-0">
              {target.isBookmarked ? (
                <BookmarkCheck className="w-4 h-4" />
              ) : (
                <Bookmark className="w-4 h-4" />
              )}
            </div>
            <div className="min-w-0">
              <h2
                id="bookmark-modal-title"
                className="text-sm sm:text-base font-semibold text-heading truncate"
              >
                {target.isBookmarked
                  ? 'Chỉnh sửa đánh dấu thẩm định'
                  : 'Lưu đánh dấu lượt hỏi đáp'}
              </h2>
              <p className="text-xs text-muted">
                Lưu lại câu hỏi & câu trả lời quan trọng để tra cứu nhanh trong hồ sơ
              </p>
            </div>
          </div>

          <button
            type="button"
            onClick={onClose}
            disabled={isBusy}
            aria-label="Đóng hộp thoại"
            className="p-1.5 rounded-lg text-muted hover:text-heading hover:bg-platinum/70 transition-colors cursor-pointer disabled:opacity-50"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* Form Body */}
        <form onSubmit={handleSubmit} className="p-5 space-y-4">
          {errorMessage && (
            <div
              role="alert"
              className="rounded-xl border border-red-200 bg-red-50/90 px-3.5 py-2.5 text-xs text-red-700 flex items-start gap-2"
            >
              <AlertCircle className="w-3.5 h-3.5 mt-0.5 text-red-600 shrink-0" />
              <span>{errorMessage}</span>
            </div>
          )}

          {/* Preview câu hỏi */}
          <div className="rounded-xl bg-surface border border-line/80 px-3.5 py-2.5 space-y-1">
            <span className="text-[11px] font-semibold uppercase tracking-wider text-muted">
              Câu hỏi thẩm định
            </span>
            <p className="text-xs sm:text-sm font-medium text-heading line-clamp-2">
              {target.userQuery}
            </p>
          </div>

          {/* Ô nhập ghi chú */}
          <div className="space-y-1.5">
            <div className="flex items-center justify-between gap-2">
              <label
                htmlFor="bookmark-note-input"
                className="text-xs font-semibold text-heading"
              >
                Ghi chú thẩm định{' '}
                <span className="font-normal text-muted">(không bắt buộc)</span>
              </label>
              <span className="text-[11px] text-muted">
                {note.length}/{MAX_NOTE_LENGTH}
              </span>
            </div>

            <textarea
              ref={textareaRef}
              id="bookmark-note-input"
              rows={4}
              maxLength={MAX_NOTE_LENGTH}
              value={note}
              onChange={(ev) => setNote(ev.target.value)}
              disabled={isBusy}
              placeholder="Nhập ghi chú, nhận định rủi ro hoặc điểm cần lưu ý cho lượt hỏi đáp này..."
              className="w-full rounded-xl border border-line bg-surface-elevated px-3.5 py-2.5 text-sm text-heading placeholder:text-muted focus:outline-none focus:ring-2 focus:ring-accent/45 focus:border-accent transition-all resize-y"
            />
          </div>

          {/* Footer actions */}
          <div className="flex flex-wrap items-center justify-between gap-3 pt-2 border-t border-line/70">
            <div>
              {target.isBookmarked && onRemove && (
                <button
                  type="button"
                  onClick={() => void handleRemove()}
                  disabled={isBusy}
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-medium border border-red-200 bg-red-50/80 text-red-700 hover:bg-red-100 transition-colors cursor-pointer disabled:opacity-50"
                >
                  {isRemoving ? (
                    <Loader2 className="w-3.5 h-3.5 animate-spin" />
                  ) : (
                    <Trash2 className="w-3.5 h-3.5" />
                  )}
                  <span>Gỡ đánh dấu</span>
                </button>
              )}
            </div>

            <div className="flex items-center gap-2 ml-auto">
              <button
                type="button"
                onClick={onClose}
                disabled={isBusy}
                className="px-3.5 py-1.5 rounded-xl text-xs font-medium border border-line bg-surface text-body hover:text-heading hover:bg-platinum/70 transition-colors cursor-pointer disabled:opacity-50"
              >
                Hủy
              </button>

              <button
                type="submit"
                disabled={isBusy}
                className="inline-flex items-center gap-1.5 px-4 py-1.5 rounded-xl text-xs font-semibold bg-brand text-brand-foreground hover:bg-brand-hover transition-colors cursor-pointer disabled:opacity-50"
              >
                {isSaving ? (
                  <Loader2 className="w-3.5 h-3.5 animate-spin" />
                ) : (
                  <BookmarkCheck className="w-3.5 h-3.5" />
                )}
                <span>
                  {target.isBookmarked ? 'Cập nhật ghi chú' : 'Lưu đánh dấu'}
                </span>
              </button>
            </div>
          </div>
        </form>
      </div>
    </div>
  )
}
