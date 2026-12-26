import type { AppraisalFieldView } from '@shared/index'
import { Check, RotateCcw, X } from 'lucide-react'
import { useState } from 'react'

interface OverrideVerdictModalProps {
  field: AppraisalFieldView
  /** Giá trị gốc mà AI đã điền (null nếu AI chưa điền được) */
  aiValue: string | null
  submitting: boolean
  error: string | null
  onSubmit: (valueText: string, comment: string) => void
  onRevert?: () => void
  onClose: () => void
}

function optionTone(option: string, selected: boolean): { card: string; dot: string } {
  const norm = option.trim().toLowerCase()
  if (norm === 'đạt') {
    return {
      card: selected
        ? 'border-emerald-500/80 bg-emerald-50/70 text-emerald-950 ring-2 ring-emerald-500/15'
        : 'border-slate-200/90 bg-white text-slate-700 hover:border-emerald-300 hover:bg-emerald-50/30',
      dot: 'bg-emerald-500',
    }
  }
  if (norm === 'không đạt') {
    return {
      card: selected
        ? 'border-rose-500/80 bg-rose-50/70 text-rose-950 ring-2 ring-rose-500/15'
        : 'border-slate-200/90 bg-white text-slate-700 hover:border-rose-300 hover:bg-rose-50/30',
      dot: 'bg-rose-500',
    }
  }
  return {
    card: selected
      ? 'border-amber-500/80 bg-amber-50/70 text-amber-950 ring-2 ring-amber-500/15'
      : 'border-slate-200/90 bg-white text-slate-700 hover:border-amber-300 hover:bg-amber-50/30',
    dot: 'bg-amber-500',
  }
}

/** Hộp thoại chuyên viên xác nhận hoặc đổi mức đánh giá trụ cột / sàng lọc */
export function OverrideVerdictModal({
  field,
  aiValue,
  submitting,
  error,
  onSubmit,
  onRevert,
  onClose,
}: OverrideVerdictModalProps) {
  const options = field.options ?? []
  const initialValue = field.override?.value_text ?? aiValue ?? options[0] ?? ''
  const [selected, setSelected] = useState<string>(initialValue)
  const [comment, setComment] = useState<string>(field.override?.comment ?? '')

  const valid = selected.trim().length > 0 && comment.trim().length > 0

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/35 backdrop-blur-[2px] p-4"
      role="dialog"
      aria-modal="true"
    >
      <div className="w-full max-w-md rounded-2xl bg-white border border-slate-200/90 shadow-[0_20px_50px_rgba(15,23,42,0.14)] overflow-hidden">
        <div className="px-6 pt-5 pb-4 border-b border-slate-100 flex items-start justify-between gap-3">
          <div>
            <h2 className="text-[15px] font-semibold tracking-tight text-slate-900">
              Xác nhận {field.name.toLowerCase()}
            </h2>
            <p className="text-xs text-slate-500 mt-1 leading-relaxed">
              Lựa chọn của bạn sẽ cập nhật trạng thái quy trình. Nội dung nhận xét của AI vẫn giữ nguyên để đối chiếu.
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Đóng"
            className="p-1 rounded-lg text-slate-400 hover:text-slate-700 hover:bg-slate-100 transition-colors cursor-pointer"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        <div className="px-6 py-5 space-y-4">
          <div className="flex items-center justify-between gap-2 rounded-xl bg-slate-50/90 border border-slate-200/70 px-3.5 py-2.5 text-xs">
            <span className="text-slate-500">Đánh giá gốc của AI</span>
            <span className="font-medium text-slate-700">{aiValue ?? 'Chưa có đánh giá'}</span>
          </div>

          <div className="space-y-2">
            <span className="block text-xs font-medium text-slate-700">Mức đánh giá chuyên viên chốt</span>
            <div className="grid grid-cols-3 gap-2">
              {options.map((opt) => {
                const active = selected === opt
                const tone = optionTone(opt, active)
                return (
                  <button
                    key={opt}
                    type="button"
                    onClick={() => setSelected(opt)}
                    className={`relative flex items-center justify-center gap-1.5 rounded-xl border px-3 py-2.5 text-xs font-medium transition-all cursor-pointer ${tone.card}`}
                  >
                    <span className={`w-1.5 h-1.5 rounded-full shrink-0 ${tone.dot}`} />
                    <span className="truncate">{opt}</span>
                    {active && <Check className="w-3.5 h-3.5 shrink-0 opacity-80" />}
                  </button>
                )
              })}
            </div>
          </div>

          <label className="block space-y-1.5">
            <span className="block text-xs font-medium text-slate-700">
              Lý do xác nhận <span className="text-rose-500">*</span>
            </span>
            <textarea
              value={comment}
              onChange={(e) => setComment(e.target.value)}
              rows={3}
              maxLength={5000}
              placeholder="Ví dụ: Đã kiểm tra thực tế sản lượng nhà máy và hợp đồng đầu ra của doanh nghiệp."
              className="w-full rounded-xl border border-slate-200/90 bg-white px-3.5 py-2.5 text-[13px] leading-relaxed text-slate-800 placeholder:text-slate-400 focus:outline-none focus:border-[#123A4D]/60 focus:ring-2 focus:ring-[#123A4D]/15 transition-all"
            />
          </label>

          {error && (
            <p className="text-xs text-rose-600 bg-rose-50 border border-rose-200/70 rounded-lg px-3 py-2">{error}</p>
          )}
        </div>

        <div className="px-6 py-4 bg-slate-50/60 border-t border-slate-100 flex items-center justify-between gap-2">
          <div>
            {field.override && onRevert && (
              <button
                type="button"
                disabled={submitting}
                onClick={onRevert}
                className="inline-flex items-center gap-1.5 text-xs font-medium text-slate-500 hover:text-slate-800 disabled:opacity-50 transition-colors cursor-pointer"
              >
                <RotateCcw className="w-3.5 h-3.5" />
                Dùng lại đánh giá AI
              </button>
            )}
          </div>
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={onClose}
              className="rounded-lg border border-slate-200 bg-white px-3.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50 transition-colors cursor-pointer"
            >
              Hủy
            </button>
            <button
              type="button"
              disabled={!valid || submitting}
              onClick={() => onSubmit(selected, comment.trim())}
              className="rounded-lg bg-[#1B475D] px-4 py-1.5 text-xs font-medium text-white shadow-2xs hover:bg-[#143648] disabled:opacity-45 transition-colors cursor-pointer"
            >
              {submitting ? 'Đang lưu...' : 'Lưu đánh giá'}
            </button>
          </div>
        </div>
      </div>
    </div>
  )
}
