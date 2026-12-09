import type { FeedbackOut, FeedbackReason } from '@shared/index'
import { AlertCircle, Loader2, ThumbsDown, Trash2, X } from 'lucide-react'
import { type FormEvent, useEffect, useState } from 'react'
import { getErrorMessage } from '@/lib/api-client'

export interface FeedbackReasonOption {
  code: FeedbackReason
  label: string
}

export const FEEDBACK_REASON_OPTIONS: FeedbackReasonOption[] = [
  {
    code: 'WRONG_CITATION',
    label: 'Trích dẫn sai nguồn / sai trang',
  },
  {
    code: 'HALLUCINATED_EVIDENCE',
    label: 'Bịa đặt bằng chứng / số liệu (Hallucination)',
  },
  {
    code: 'MISSING_EVIDENCE',
    label: 'Bỏ sót tài liệu / bằng chứng quan trọng',
  },
  {
    code: 'OUTDATED_SOURCE',
    label: 'Sử dụng văn bản / dữ liệu đã hết hiệu lực',
  },
  {
    code: 'CALCULATION_ERROR',
    label: 'Sai sót trong tính toán chỉ số tài chính',
  },
  {
    code: 'WRONG_SCOPE_AGGREGATION',
    label: 'Gộp nhầm phạm vi kỳ báo cáo / đơn vị',
  },
  {
    code: 'UNJUSTIFIED_REASONING',
    label: 'Lập luận thiếu căn cứ thuyết phục',
  },
  {
    code: 'POLICY_VIOLATION',
    label: 'Áp dụng sai quy định / chính sách tín dụng',
  },
  {
    code: 'CONTRADICTORY_CONCLUSION',
    label: 'Kết luận mâu thuẫn với bằng chứng trích xuất',
  },
  {
    code: 'OTHER',
    label: 'Nguyên nhân khác',
  },
]

export interface FeedbackModalTarget {
  turnId: string
  threadId: string
  userQuery: string
  existingFeedback?: FeedbackOut | null
}

export interface FeedbackModalProps {
  isOpen: boolean
  target: FeedbackModalTarget | null
  onClose: () => void
  onSubmit: (payload: {
    reasons: FeedbackReason[]
    comment: string | null
  }) => Promise<void>
  onRemove?: () => Promise<void>
}

const MAX_COMMENT_LENGTH = 5000

export function FeedbackModal({
  isOpen,
  target,
  onClose,
  onSubmit,
  onRemove,
}: FeedbackModalProps) {
  const [selectedReasons, setSelectedReasons] = useState<FeedbackReason[]>([])
  const [comment, setComment] = useState('')
  const [isSubmitting, setIsSubmitting] = useState(false)
  const [isRemoving, setIsRemoving] = useState(false)
  const [errorMessage, setErrorMessage] = useState<string | null>(null)

  useEffect(() => {
    if (isOpen && target) {
      const existing = target.existingFeedback
      if (existing && existing.rating === 'BAD') {
        setSelectedReasons(existing.reasons ?? [])
        setComment(existing.comment ?? '')
      } else {
        setSelectedReasons([])
        setComment('')
      }
      setErrorMessage(null)
      setIsSubmitting(false)
      setIsRemoving(false)
    }
  }, [isOpen, target])

  useEffect(() => {
    if (!isOpen) return

    function handleKeyDown(ev: KeyboardEvent) {
      if (ev.key === 'Escape' && !isSubmitting && !isRemoving) {
        onClose()
      }
    }

    window.addEventListener('keydown', handleKeyDown)
    return () => window.removeEventListener('keydown', handleKeyDown)
  }, [isOpen, isSubmitting, isRemoving, onClose])

  if (!isOpen || !target) {
    return null
  }

  const isBusy = isSubmitting || isRemoving
  const hasExistingBadFeedback = target.existingFeedback?.rating === 'BAD'

  function toggleReason(code: FeedbackReason) {
    if (isBusy) return
    setSelectedReasons((prev) =>
      prev.includes(code) ? prev.filter((item) => item !== code) : [...prev, code],
    )
  }

  async function handleSubmit(ev: FormEvent) {
    ev.preventDefault()
    if (isBusy || selectedReasons.length === 0) return

    setIsSubmitting(true)
    setErrorMessage(null)
    try {
      const cleanedComment = comment.trim() ? comment.trim() : null
      await onSubmit({
        reasons: selectedReasons,
        comment: cleanedComment,
      })
      onClose()
    } catch (error) {
      setErrorMessage(
        getErrorMessage(error, 'Không thể gửi đánh giá phản hồi. Vui lòng thử lại.'),
      )
      setIsSubmitting(false)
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
      setErrorMessage(
        getErrorMessage(error, 'Không thể rút lại đánh giá. Vui lòng thử lại.'),
      )
      setIsRemoving(false)
    }
  }

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="feedback-modal-title"
      className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-heading/45 backdrop-blur-xs"
      onClick={(ev) => {
        if (ev.target === ev.currentTarget && !isBusy) {
          onClose()
        }
      }}
    >
      <div className="w-full max-w-lg max-h-[90vh] flex flex-col rounded-2xl bg-surface-elevated border border-line shadow-xl overflow-hidden">
        {/* Header */}
        <div className="flex items-center justify-between gap-3 px-5 py-4 border-b border-line/80 bg-surface/60 shrink-0">
          <div className="flex items-center gap-2.5 min-w-0">
            <div className="w-8 h-8 rounded-xl bg-red-50 border border-red-200 flex items-center justify-center text-red-600 shrink-0">
              <ThumbsDown className="w-4 h-4" />
            </div>
            <div className="min-w-0">
              <h2
                id="feedback-modal-title"
                className="text-sm sm:text-base font-semibold text-heading truncate"
              >
                Báo cáo phản hồi chưa chính xác
              </h2>
              <p className="text-xs text-muted">
                Chọn ít nhất 1 nguyên nhân để hệ thống cải thiện chất lượng thẩm định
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

        {/* Form */}
        <form onSubmit={handleSubmit} className="flex flex-col flex-1 min-h-0 overflow-hidden">
          <div className="flex-1 overflow-y-auto p-5 space-y-4">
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
                Lượt hỏi đáp đang đánh giá
              </span>
              <p className="text-xs sm:text-sm font-medium text-heading line-clamp-2">
                {target.userQuery}
              </p>
            </div>

            {/* Danh sách nguyên nhân lỗi */}
            <div className="space-y-2">
              <div className="flex items-center justify-between gap-2">
                <span className="text-xs font-semibold text-heading">
                  Nguyên nhân lỗi <span className="text-red-600">*</span>
                </span>
                <span
                  className={`text-[11px] ${
                    selectedReasons.length > 0 ? 'text-red-600 font-medium' : 'text-muted'
                  }`}
                >
                  Đã chọn {selectedReasons.length} nguyên nhân
                </span>
              </div>

              <div
                role="group"
                aria-label="Danh sách nguyên nhân lỗi"
                className="rounded-xl border border-line bg-surface-elevated divide-y divide-line/60 overflow-hidden"
              >
                {FEEDBACK_REASON_OPTIONS.map((option) => {
                  const isSelected = selectedReasons.includes(option.code)
                  return (
                    <button
                      key={option.code}
                      type="button"
                      onClick={() => toggleReason(option.code)}
                      disabled={isBusy}
                      aria-pressed={isSelected}
                      className={`group w-full flex items-center gap-3 px-3.5 py-2.5 text-left text-[13px] transition-colors cursor-pointer disabled:opacity-50 disabled:cursor-not-allowed ${
                        isSelected
                          ? 'bg-red-50/70 text-heading font-medium hover:bg-red-50'
                          : 'bg-surface-elevated text-body hover:bg-surface/80 hover:text-heading'
                      }`}
                    >
                      <span
                        aria-hidden="true"
                        className={`w-4 h-4 rounded-full border-[1.5px] flex items-center justify-center shrink-0 transition-colors ${
                          isSelected
                            ? 'border-red-600 bg-surface-elevated'
                            : 'border-silver bg-surface-elevated group-hover:border-brand/60'
                        }`}
                      >
                        {isSelected && (
                          <span className="w-2 h-2 rounded-full bg-red-600" />
                        )}
                      </span>
                      <span className="leading-snug">{option.label}</span>
                    </button>
                  )
                })}
              </div>
            </div>

            {/* Ô nhập nhận xét chi tiết */}
            <div className="space-y-1.5">
              <div className="flex items-center justify-between gap-2">
                <label
                  htmlFor="feedback-comment-input"
                  className="text-xs font-semibold text-heading"
                >
                  Nhận xét chi tiết{' '}
                  <span className="font-normal text-muted">(không bắt buộc)</span>
                </label>
                <span className="text-[11px] text-muted">
                  {comment.length}/{MAX_COMMENT_LENGTH}
                </span>
              </div>

              <textarea
                id="feedback-comment-input"
                rows={3}
                maxLength={MAX_COMMENT_LENGTH}
                value={comment}
                onChange={(ev) => setComment(ev.target.value)}
                disabled={isBusy}
                placeholder="Mô tả cụ thể điểm sai lệch (ví dụ: sai số liệu cột năm 2024 tại trang 5 BCTC)..."
                className="w-full rounded-xl border border-line bg-surface-elevated px-3.5 py-2.5 text-sm text-heading placeholder:text-muted focus:outline-none focus:ring-2 focus:ring-accent/45 focus:border-accent transition-all resize-y"
              />
            </div>
          </div>

          {/* Footer actions */}
          <div className="flex flex-wrap items-center justify-between gap-3 px-5 py-3.5 border-t border-line/80 bg-surface/60 shrink-0">
            <div>
              {hasExistingBadFeedback && onRemove && (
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
                  <span>Rút lại đánh giá</span>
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
                disabled={selectedReasons.length === 0 || isBusy}
                className="inline-flex items-center gap-1.5 px-4 py-1.5 rounded-xl text-xs font-semibold bg-brand text-brand-foreground hover:bg-brand-hover transition-colors cursor-pointer disabled:opacity-50 disabled:cursor-not-allowed"
              >
                {isSubmitting ? (
                  <Loader2 className="w-3.5 h-3.5 animate-spin" />
                ) : (
                  <ThumbsDown className="w-3.5 h-3.5" />
                )}
                <span>Gửi đánh giá</span>
              </button>
            </div>
          </div>
        </form>
      </div>
    </div>
  )
}
