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
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/70 backdrop-blur-xs">
      <div className="w-full max-w-lg rounded-2xl bg-zinc-900 border border-zinc-800 shadow-2xl overflow-hidden animate-in fade-in zoom-in-95 duration-150">
        {/* Header */}
        <div className="px-6 py-4 border-b border-zinc-800 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="p-2 rounded-lg bg-blue-950 text-blue-400 border border-blue-900">
              <FileText className="w-5 h-5" />
            </div>
            <div>
              <h3 className="font-bold text-zinc-100">Xử lý hồ sơ đề nghị cấp tín dụng</h3>
              <p className="text-xs text-zinc-400">
                Mã hồ sơ: <span className="font-mono text-blue-400 break-all">{application.application_id}</span>
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="p-1.5 rounded-lg text-zinc-400 hover:text-zinc-100 hover:bg-zinc-800 transition"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* Content */}
        <form onSubmit={handleSubmit} className="p-6 space-y-5">
          {error && <ErrorAlert message={error} />}

          {/* Application Info Card */}
          <div className="p-4 rounded-xl bg-zinc-800/70 border border-zinc-700/60 space-y-2.5 text-xs text-zinc-300">
            <div className="flex justify-between">
              <span className="text-zinc-400">Doanh nghiệp:</span>
              <span className="font-semibold text-zinc-100">{application.company_name}</span>
            </div>
            <div className="flex justify-between">
              <span className="text-zinc-400">Mã số thuế:</span>
              <span className="font-mono text-zinc-200">{application.tax_code}</span>
            </div>
            <div className="flex justify-between">
              <span className="text-zinc-400">Số tiền đề nghị:</span>
              <span className="font-bold text-blue-400">
                {formatCurrencyFull(application.requested_amount, application.currency)} (
                {formatCurrencyShort(application.requested_amount)})
              </span>
            </div>
            <div className="flex justify-between">
              <span className="text-zinc-400">Kỳ hạn vay:</span>
              <span className="text-zinc-200">{application.loan_term_months} tháng</span>
            </div>
            <div className="flex justify-between">
              <span className="text-zinc-400">Phương thức cấp:</span>
              <span className="text-zinc-200">{application.facility_type}</span>
            </div>
            {application.loan_purpose && (
              <div className="pt-1.5 border-t border-zinc-700/60">
                <span className="text-zinc-400">Mục đích vay: </span>
                <span className="text-zinc-200">{application.loan_purpose}</span>
              </div>
            )}
          </div>

          {/* Assignment Section */}
          <div className="space-y-2">
            <label className="block text-xs font-semibold text-zinc-300 flex items-center gap-1.5">
              <UserCheck className="w-3.5 h-3.5 text-blue-400" />
              Phân công chuyên viên thẩm định (Analyst):
            </label>
            {loadingAnalysts ? (
              <div className="flex items-center gap-2 text-xs text-zinc-400 py-2">
                <Spinner /> Đang tải danh sách chuyên viên...
              </div>
            ) : (
              <select
                value={selectedAnalystId}
                onChange={(e) => setSelectedAnalystId(e.target.value)}
                className="w-full px-3 py-2.5 rounded-lg bg-zinc-800 border border-zinc-700 text-sm text-zinc-100 focus:outline-none focus:ring-2 focus:ring-blue-500"
              >
                <option value="">-- Chưa chỉ định (hoặc phân công sau) --</option>
                {analysts.map((analyst) => (
                  <option key={analyst.user_id} value={analyst.user_id}>
                    {analyst.username} ({analyst.email})
                  </option>
                ))}
              </select>
            )}
            <div className="p-3 rounded-lg bg-blue-950/40 border border-blue-900/60 text-[11px] text-blue-300 space-y-1">
              <p className="font-semibold text-blue-200">Quy trình xử lý hồ sơ:</p>
              <p>• Workspace sẽ được tạo ở trạng thái ban đầu là <strong>CREATED</strong> (chưa cho phép truy cập).</p>
              <p>• Hệ thống tự động đẩy task sang Worker để đồng bộ tài liệu và bóc tách dữ liệu.</p>
              <p>• Worker xử lý xong sẽ cập nhật sang <strong>READY</strong> để Credit Analyst có thể bắt đầu thao tác thẩm định.</p>
            </div>
          </div>

          {/* Action buttons */}
          <div className="pt-3 border-t border-zinc-800 flex items-center justify-end gap-3">
            <Button variant="ghost" onClick={onClose} disabled={submitting}>
              Hủy
            </Button>
            <Button
              type="submit"
              variant="primary"
              loading={submitting}
              className="bg-blue-600 hover:bg-blue-500 font-semibold"
            >
              Bắt đầu xử lý
            </Button>
          </div>
        </form>
      </div>
    </div>
  )
}
