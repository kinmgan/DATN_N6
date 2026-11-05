import { useEffect, useState } from 'react'
import { FileText, UserCheck, X } from 'lucide-react'
import type { CreditApplicationListItem } from '@/services/applicationsService'
import { applicationsService } from '@/services/applicationsService'
import type { UsersOut } from '@/services/usersService'
import { usersService } from '@/services/usersService'
import { Button, ErrorAlert, Spinner } from '@/components/ui/primitives'
import { formatCurrencyFull, formatCurrencyShort } from './ApplicationTable'

interface ProcessApplicationModalProps {
  application: CreditApplicationListItem
  onClose: () => void
  onSuccess: () => void
}

export function ProcessApplicationModal({
  application,
  onClose,
  onSuccess,
}: ProcessApplicationModalProps) {
  const [analysts, setAnalysts] = useState<UsersOut[]>([])
  const [selectedAnalystId, setSelectedAnalystId] = useState<string>(
    application.assigned_analyst_id || ''
  )
  const [loadingAnalysts, setLoadingAnalysts] = useState(false)
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    let mounted = true
    async function loadAnalysts() {
      setLoadingAnalysts(true)
      try {
        const res = await usersService.list({ role: 'ANALYST', is_active: true, limit: 50 })
        if (mounted) {
          setAnalysts(res.items)
        }
      } catch {
        if (mounted) {
          setError('Không thể tải danh sách chuyên viên. Bạn vẫn có thể khởi tạo xử lý mà không cần phân công ngay.')
        }
      } finally {
        if (mounted) setLoadingAnalysts(false)
      }
    }
    loadAnalysts()
    return () => {
      mounted = false
    }
  }, [])

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setSubmitting(true)
    setError('')
    try {
      await applicationsService.process(
        application.application_id,
        selectedAnalystId || undefined
      )
      onSuccess()
    } catch {
      setError('Xảy ra lỗi khi xử lý hồ sơ vay. Vui lòng thử lại.')
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50 backdrop-blur-xs">
      <div className="w-full max-w-lg rounded-2xl bg-page border border-line shadow-2xl overflow-hidden animate-in fade-in zoom-in-95 duration-150">
        {/* Header */}
        <div className="px-6 py-4 border-b border-line bg-surface flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="p-2 rounded-lg bg-brand/10 text-brand border border-brand/30">
              <FileText className="w-5 h-5" />
            </div>
            <div>
              <h3 className="font-bold font-heading text-heading">Xử lý hồ sơ đề nghị cấp tín dụng</h3>
              <p className="text-xs text-muted">
                Mã hồ sơ: <span className="font-mono text-brand break-all">{application.application_id}</span>
              </p>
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
        <form onSubmit={handleSubmit} className="p-6 space-y-5">
          {error && <ErrorAlert message={error} />}

          {/* Application Info Card */}
          <div className="p-4 rounded-xl bg-surface border border-line space-y-2.5 text-xs text-body">
            <div className="flex justify-between">
              <span className="text-muted">Doanh nghiệp:</span>
              <span className="font-semibold text-heading">{application.company_name}</span>
            </div>
            <div className="flex justify-between">
              <span className="text-muted">Mã số thuế:</span>
              <span className="font-mono text-body">{application.tax_code}</span>
            </div>
            <div className="flex justify-between">
              <span className="text-muted">Số tiền đề nghị:</span>
              <span className="font-bold text-brand">
                {formatCurrencyFull(application.requested_amount, application.currency)} (
                {formatCurrencyShort(application.requested_amount)})
              </span>
            </div>
            <div className="flex justify-between">
              <span className="text-muted">Kỳ hạn vay:</span>
              <span className="text-body">{application.loan_term_months} tháng</span>
            </div>
            <div className="flex justify-between">
              <span className="text-muted">Phương thức cấp:</span>
              <span className="text-body">{application.facility_type}</span>
            </div>
            {application.loan_purpose && (
              <div className="pt-1.5 border-t border-line">
                <span className="text-muted">Mục đích vay: </span>
                <span className="text-body">{application.loan_purpose}</span>
              </div>
            )}
          </div>

          {/* Assignment Section */}
          <div className="space-y-2">
            <label className="block text-xs font-semibold text-heading flex items-center gap-1.5">
              <UserCheck className="w-3.5 h-3.5 text-brand" />
              Phân công chuyên viên thẩm định (Analyst):
            </label>
            {loadingAnalysts ? (
              <div className="flex items-center gap-2 text-xs text-muted py-2">
                <Spinner /> Đang tải danh sách chuyên viên...
              </div>
            ) : (
              <select
                value={selectedAnalystId}
                onChange={(e) => setSelectedAnalystId(e.target.value)}
                className="w-full px-3 py-2.5 rounded-lg bg-page border border-line text-sm text-heading focus:outline-none focus:ring-2 focus:ring-brand/30 focus:border-brand"
              >
                <option value="">-- Chưa chỉ định (hoặc phân công sau) --</option>
                {analysts.map((analyst) => (
                  <option key={analyst.user_id} value={analyst.user_id}>
                    {analyst.username} ({analyst.email})
                  </option>
                ))}
              </select>
            )}
            <div className="p-3 rounded-lg bg-surface border border-line text-[11px] text-body space-y-1">
              <p className="font-semibold text-heading">Quy trình xử lý hồ sơ:</p>
              <p>• Workspace sẽ được tạo ở trạng thái ban đầu là <strong>CREATED</strong> (chưa cho phép truy cập).</p>
              <p>• Hệ thống tự động đẩy task sang Worker để đồng bộ tài liệu và bóc tách dữ liệu.</p>
              <p>• Worker xử lý xong sẽ cập nhật sang <strong>READY</strong> để Credit Analyst có thể bắt đầu thao tác thẩm định.</p>
            </div>
          </div>

          {/* Action buttons */}
          <div className="pt-3 border-t border-line flex items-center justify-end gap-3">
            <Button variant="ghost" onClick={onClose} disabled={submitting}>
              Hủy
            </Button>
            <Button
              type="submit"
              variant="primary"
              loading={submitting}
              className="font-semibold"
            >
              Bắt đầu xử lý
            </Button>
          </div>
        </form>
      </div>
    </div>
  )
}
