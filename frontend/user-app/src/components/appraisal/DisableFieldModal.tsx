import type { AppraisalFieldView, FeedbackReason } from '@shared/index'
import { X } from 'lucide-react'
import { useState } from 'react'
import { FEEDBACK_REASON_OPTIONS } from '@/components/conversation/FeedbackModal'

interface DisableFieldModalProps {
  field: AppraisalFieldView
  /** Mục đã có kết quả: tắt giá trị của lần sinh đang xem. Chưa có: tắt field cho cả hồ sơ */
  generated: boolean
  submitting: boolean
  error: string | null
  onSubmit: (reasons: FeedbackReason[], comment: string) => void
  onClose: () => void
}

/** Vô hiệu hóa một field: bắt buộc chọn lý do (bộ mã UC-09) và ghi nhận xét */
export function DisableFieldModal({ field, generated, submitting, error, onSubmit, onClose }: DisableFieldModalProps) {
  const [reasons, setReasons] = useState<FeedbackReason[]>(generated ? [] : ['OTHER'])
  const [comment, setComment] = useState('')
  const valid = reasons.length > 0 && comment.trim().length > 0

  const toggle = (code: FeedbackReason) =>
    setReasons((prev) => (prev.includes(code) ? prev.filter((r) => r !== code) : [...prev, code]))

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4" role="dialog" aria-modal="true">
      <div className="w-full max-w-lg rounded-2xl bg-surface-elevated border border-line shadow-xl p-5 space-y-4">
        <div className="flex items-start justify-between gap-3">
          <div>
            <h2 className="text-base font-semibold text-heading">Vô hiệu hóa “{field.name}”</h2>
            <p className="text-xs text-muted mt-0.5">
              {generated
                ? 'Áp dụng cho kết quả đang hiển thị. Khi sinh lại, field sẽ hiện lại với giá trị mới.'
                : 'Mục chưa sinh nên field được tắt cho cả hồ sơ này, kể cả sau khi sinh.'}{' '}
              Field đã tắt sẽ thu gọn và không in; mọi chuyên viên được phân công đều bật lại được.
            </p>
          </div>
          <button type="button" onClick={onClose} className="text-muted hover:text-heading cursor-pointer" aria-label="Đóng">
            <X className="w-4 h-4" />
          </button>
        </div>

        {generated && <fieldset className="space-y-1.5">
          <legend className="text-xs font-medium text-heading mb-1">Lý do (chọn ít nhất một)</legend>
          {FEEDBACK_REASON_OPTIONS.map((o) => (
            <label key={o.code} className="flex items-start gap-2 text-sm text-body cursor-pointer">
              <input
                type="checkbox"
                checked={reasons.includes(o.code)}
                onChange={() => toggle(o.code)}
                className="mt-1"
              />
              {o.label}
            </label>
          ))}
        </fieldset>}

        <label className="block space-y-1">
          <span className="text-xs font-medium text-heading">{generated ? 'Nhận xét (bắt buộc)' : 'Vì sao field không phù hợp (bắt buộc)'}</span>
          <textarea
            value={comment}
            onChange={(e) => setComment(e.target.value)}
            rows={3}
            maxLength={5000}
            className="w-full rounded-lg border border-line bg-surface px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-accent/40"
            placeholder={generated ? 'Ví dụ: lệch với tờ khai thuế' : 'Ví dụ: doanh nghiệp không có công ty con'}
          />
        </label>

        {error && <p className="text-xs text-red-600">{error}</p>}
        <div className="flex justify-end gap-2">
          <button type="button" onClick={onClose} className="rounded-lg border border-line px-3.5 py-1.5 text-sm text-heading hover:bg-surface cursor-pointer">
            Hủy
          </button>
          <button
            type="button"
            disabled={!valid || submitting}
            onClick={() => onSubmit(reasons, comment.trim())}
            className="rounded-lg bg-brand px-3.5 py-1.5 text-sm font-medium text-brand-foreground hover:bg-brand-hover disabled:opacity-50 cursor-pointer"
          >
            {submitting ? 'Đang lưu...' : 'Vô hiệu hóa'}
          </button>
        </div>
      </div>
    </div>
  )
}
