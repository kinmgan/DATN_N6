import { useState } from 'react'
import { AlertTriangle, X } from 'lucide-react'
import type { CreditApplicationListItem } from '@/services/applicationsService'
import { applicationsService } from '@/services/applicationsService'
import { Button, ErrorAlert } from '@/components/ui/primitives'

interface CloseApplicationModalProps {
  application: CreditApplicationListItem
  onClose: () => void
  onSuccess: () => void
}

export function CloseApplicationModal({
  application,
  onClose,
  onSuccess,
}: CloseApplicationModalProps) {
  const [reason, setReason] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState('')

  const handleConfirm = async () => {
    setSubmitting(true)
    setError('')
    try {
      await applicationsService.close(application.application_id, reason || undefined)
      onSuccess()
    } catch {
      setError('Không thể đóng hồ sơ vay. Vui lòng thử lại.')
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50 backdrop-blur-xs">
      <div className="w-full max-w-md rounded-2xl bg-page border border-line shadow-2xl overflow-hidden animate-in fade-in zoom-in-95 duration-150">
        {/* Header */}
        <div className="px-6 py-4 border-b border-line bg-surface flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="p-2 rounded-lg bg-red-50 text-red-600 border border-red-200">
              <AlertTriangle className="w-5 h-5" />
            </div>
            <div>
              <h3 className="font-bold font-heading text-heading">Xác nhận đóng hồ sơ vay</h3>
              <p className="text-xs font-mono text-red-600 break-all">{application.application_id}</p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="p-1.5 rounded-lg text-muted hover:text-heading hover:bg-page transition cursor-pointer"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* Content */}
        <div className="p-6 space-y-4">
          {error && <ErrorAlert message={error} />}

          <p className="text-sm text-body">
            Bạn có chắc chắn muốn đóng hồ sơ vay của doanh nghiệp{' '}
            <strong className="text-heading">{application.company_name}</strong>?
          </p>

          <div className="p-3.5 rounded-xl bg-red-50 border border-red-200 text-xs text-red-700 space-y-1">
            <p className="font-semibold text-red-800">Lưu ý quan trọng:</p>
            <p>
              • Trạng thái hồ sơ sẽ chuyển sang <span className="font-mono font-bold">CLOSED</span>.
            </p>
            <p>
              • Nếu hồ sơ đã có Workspace, Workspace cũng sẽ bị đóng và chuyên viên thẩm định sẽ không
              thể truy cập hoặc thao tác tiếp.
            </p>
          </div>

          <div className="space-y-1.5">
            <label className="block text-xs font-medium text-muted">
              Lý do đóng hồ sơ (tùy chọn):
            </label>
            <input
              type="text"
              value={reason}
              onChange={(e) => setReason(e.target.value)}
              placeholder="VD: Khách hàng rút hồ sơ, từ chối cấp tín dụng..."
              className="w-full px-3 py-2 rounded-lg bg-page border border-line text-sm text-heading placeholder:text-muted focus:outline-none focus:ring-2 focus:ring-red-500/30 focus:border-red-500"
            />
          </div>

          {/* Action buttons */}
          <div className="pt-3 border-t border-line flex items-center justify-end gap-3">
            <Button variant="ghost" onClick={onClose} disabled={submitting}>
              Hủy
            </Button>
            <button
              type="button"
              onClick={handleConfirm}
              disabled={submitting}
              className="px-4 py-2 rounded-lg text-sm font-bold bg-red-600 hover:bg-red-700 text-white transition shadow-2xs disabled:opacity-50 cursor-pointer"
            >
              {submitting ? 'Đang xử lý...' : 'Xác nhận đóng hồ sơ'}
            </button>
          </div>
        </div>
      </div>
    </div>
  )
}

