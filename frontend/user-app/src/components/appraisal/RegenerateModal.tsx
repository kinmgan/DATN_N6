import type { AppraisalSectionView } from '@shared/index'
import { X } from 'lucide-react'
import { useState } from 'react'

interface RegenerateModalProps {
  section: AppraisalSectionView
  submitting: boolean
  error: string | null
  /** `undefined` = giữ chỉ dẫn cũ, `''` = bỏ chỉ dẫn */
  onSubmit: (hint: string | undefined) => void
  onClose: () => void
}

export function RegenerateModal({ section, submitting, error, onSubmit, onClose }: RegenerateModalProps) {
  const previous = section.generation?.hint ?? ''
  const [hint, setHint] = useState(previous)
  const submit = () => onSubmit(hint.trim() === previous.trim() ? undefined : hint.trim())

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4" role="dialog" aria-modal="true">
      <div className="w-full max-w-lg rounded-2xl bg-surface-elevated border border-line shadow-xl p-5 space-y-4">
        <div className="flex items-start justify-between gap-3">
          <div>
            <h2 className="text-base font-semibold text-heading">
              {section.status === 'NOT_GENERATED' ? 'Sinh' : 'Sinh lại'} “{section.title}”
            </h2>
            <p className="text-xs text-muted mt-0.5">
              {section.generation
                ? 'Kết quả cũ vẫn được giữ lại. Field đã vô hiệu hóa ở kết quả hiện tại sẽ hiện lại để bạn kiểm tra giá trị mới.'
                : 'Field đã vô hiệu hóa khi mục chưa sinh vẫn giữ nguyên trạng thái.'}
            </p>
          </div>
          <button type="button" onClick={onClose} className="text-muted hover:text-heading cursor-pointer" aria-label="Đóng">
            <X className="w-4 h-4" />
          </button>
        </div>
        <label className="block space-y-1">
          <span className="text-xs font-medium text-heading">Chỉ dẫn thêm cho AI (tùy chọn)</span>
          <textarea
            value={hint}
            onChange={(e) => setHint(e.target.value)}
            rows={4}
            maxLength={2000}
            placeholder="Ví dụ: dùng BCTC đã kiểm toán, bỏ qua số liệu quý"
            className="w-full rounded-lg border border-line bg-surface px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-accent/40"
          />
          <span className="text-[11px] text-muted">
            Để nguyên = giữ chỉ dẫn lần trước{previous ? '' : ' (chưa có)'}; xóa trắng = bỏ chỉ dẫn.
          </span>
        </label>
        {error && <p className="text-xs text-red-600">{error}</p>}
        <div className="flex justify-end gap-2">
          <button type="button" onClick={onClose} className="rounded-lg border border-line px-3.5 py-1.5 text-sm text-heading hover:bg-surface cursor-pointer">
            Hủy
          </button>
          <button
            type="button"
            disabled={submitting}
            onClick={submit}
            className="rounded-lg bg-brand px-3.5 py-1.5 text-sm font-medium text-brand-foreground hover:bg-brand-hover disabled:opacity-50 cursor-pointer"
          >
            {submitting ? 'Đang gửi...' : 'Bắt đầu'}
          </button>
        </div>
      </div>
    </div>
  )
}
