import { useEffect, useState } from 'react'
import {
  Building2,
  CheckCircle2,
  Coins,
  FileText,
  Layers,
  UserCheck,
  X,
} from 'lucide-react'
import { Button, ErrorAlert, Spinner } from '@/components/ui/primitives'
import type {
  CreditApplicationDetail,
  CreditApplicationListItem,
  ProcessResult,
} from '@/services/applicationsService'
import { applicationsService } from '@/services/applicationsService'
import type { UsersOut } from '@/services/usersService'
import { usersService } from '@/services/usersService'
import { formatCurrencyFull, formatCurrencyShort } from './ApplicationTable'

interface ApplicationDetailViewProps {
  applicationId: string
  initialItem?: CreditApplicationListItem
  onClose: () => void
  onProcessed?: () => void
}

export function ApplicationDetailView({
  applicationId,
  initialItem,
  onClose,
  onProcessed,
}: ApplicationDetailViewProps) {
  // Step 10 & 15: getApplicationDetails
  const [detail, setDetail] = useState<CreditApplicationDetail | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  // Step 17 & 18: Click process
  const [analysts, setAnalysts] = useState<UsersOut[]>([])
  const [selectedAnalystId, setSelectedAnalystId] = useState<string>('')
  const [processing, setProcessing] = useState(false)
  const [processError, setProcessError] = useState('')

  // Step 30 & 31: processResult
  const [processResult, setProcessResult] = useState<ProcessResult | null>(null)

  const effectiveWorkspaceStatus =
    initialItem?.workspace_status === 'READY'
      ? 'READY'
      : (processResult?.workspace_status ?? detail?.workspace_status ?? null)
  const effectiveWorkspaceId =
    initialItem?.workspace_id ?? processResult?.workspace_id ?? detail?.workspace_id ?? null
  const isRealtimeReady =
    initialItem?.workspace_status === 'READY' &&
    ((detail != null && detail.workspace_status !== 'READY') ||
      (processResult != null && processResult.workspace_status !== 'READY'))

  // 1. Tải chi tiết hồ sơ (Step 10: getApplicationDetails)
  useEffect(() => {
    let mounted = true
    async function fetchDetail() {
      setLoading(true)
      setError('')
      try {
        const data = await applicationsService.getApplicationDetails(applicationId)
        if (mounted) {
          setDetail(data)
          if (data.assigned_analyst_id) {
            setSelectedAnalystId(data.assigned_analyst_id)
          }
        }
      } catch {
        if (mounted) setError('Không thể tải chi tiết hồ sơ vay.')
      } finally {
        if (mounted) setLoading(false)
      }
    }
    fetchDetail()
    return () => {
      mounted = false
    }
  }, [applicationId])

  // Tải danh sách Analyst để phân công
  useEffect(() => {
    let mounted = true
    async function loadAnalysts() {
      try {
        const res = await usersService.list({ role: 'ANALYST', is_active: true, limit: 50 })
        if (mounted) setAnalysts(res.items)
      } catch {
        // Có thể phân công sau
      }
    }
    loadAnalysts()
    return () => {
      mounted = false
    }
  }, [])

  // 2. Thao tác xử lý hồ sơ (Step 17 -> Step 18: Click process -> processApplication)
  const handleProcess = async () => {
    setProcessing(true)
    setProcessError('')
    try {
      // Step 18: processApplication(application_id)
      const result = await applicationsService.processApplication(
        applicationId,
        selectedAnalystId || undefined
      )
      // Step 30 & 31: processResult
      setProcessResult(result)

      // Cập nhật lại detail hiển thị
      if (detail) {
        setDetail({
          ...detail,
          status: result.application_status,
          workspace_id: result.workspace_id,
          workspace_status: result.workspace_status,
          assigned_analyst_id: result.assigned_analyst_id,
          assigned_analyst_name: result.assigned_analyst_name,
        })
      }
      onProcessed?.()
    } catch {
      setProcessError('Xảy ra lỗi khi xử lý hồ sơ. Vui lòng thử lại.')
    } finally {
      setProcessing(false)
    }
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50 backdrop-blur-xs">
      <div className="w-full max-w-2xl max-h-[90vh] flex flex-col rounded-2xl bg-page border border-line shadow-2xl overflow-hidden animate-in fade-in zoom-in-95 duration-150">
        {/* Header */}
        <div className="px-6 py-4 border-b border-line flex items-center justify-between shrink-0 bg-surface">
          <div className="flex items-center gap-3">
            <div className="p-2.5 rounded-lg bg-brand/10 text-brand border border-brand/30">
              <FileText className="w-5 h-5" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h3 className="font-bold font-heading text-heading text-base">Chi tiết hồ sơ đề nghị cấp tín dụng</h3>
              </div>
              
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="p-1.5 rounded-lg text-muted hover:text-heading hover:bg-page transition cursor-pointer"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Body (Step 16: Display application details) */}
        <div className="flex-1 overflow-y-auto p-6 space-y-6">
          {error && <ErrorAlert message={error} />}
          {processError && <ErrorAlert message={processError} />}

          {isRealtimeReady && (
            <div className="p-3.5 rounded-xl bg-brand/10 border border-brand/30 text-xs text-heading flex items-center gap-2 animate-in fade-in duration-200">
              <CheckCircle2 className="w-4 h-4 text-brand shrink-0" />
              <span>
                <strong>Cập nhật realtime:</strong> Worker đã hoàn tất xử lý tài liệu. Workspace đã chuyển sang trạng thái <strong>READY</strong>!
              </span>
            </div>
          )}

          {/* Step 31: Display process result banner if processed */}
          {processResult && (
            <div className="p-4 rounded-xl bg-brand/10 border border-brand/30 text-body text-xs space-y-2 animate-in fade-in duration-200">
              <div className="flex items-center gap-2 text-sm font-bold text-brand">
                <CheckCircle2 className="w-5 h-5" />
                <span>Khởi tạo Workspace thành công!</span>
              </div>
              <p className="text-body leading-relaxed">
                {effectiveWorkspaceStatus === 'READY'
                  ? 'Worker đã xử lý xong toàn bộ tài liệu! Workspace đã sẵn sàng (READY).'
                  : processResult.message}
              </p>
              <div className="pt-2 border-t border-brand/20 grid grid-cols-2 gap-2 font-mono text-[11px]">
                <div>
                  <span className="text-muted">Trạng thái hồ sơ: </span>
                  <span className="text-brand font-bold">{processResult.application_status}</span>
                </div>
                <div>
                  <span className="text-muted">Trạng thái Workspace: </span>
                  <span className="text-heading font-bold">{effectiveWorkspaceStatus ?? processResult.workspace_status}</span>
                </div>
                <div>
                  <span className="text-muted">Workspace ID: </span>
                  <span className="text-body">{effectiveWorkspaceId ?? processResult.workspace_id}</span>
                </div>
                {processResult.assigned_analyst_name && (
                  <div>
                    <span className="text-muted">Chuyên viên phụ trách: </span>
                    <span className="text-heading font-bold">
                      {processResult.assigned_analyst_name}
                    </span>
                  </div>
                )}
              </div>
            </div>
          )}

          {loading && !detail ? (
            <div className="py-16 text-center text-muted flex flex-col items-center justify-center gap-2">
              <Spinner />
              <span className="text-xs">Đang tải chi tiết hồ sơ...</span>
            </div>
          ) : detail ? (
            <>
              {/* 1. Thông tin doanh nghiệp */}
              <div className="rounded-xl border border-line bg-surface p-4 space-y-3">
                <div className="flex items-center gap-2 text-xs font-bold text-brand uppercase tracking-wide">
                  <Building2 className="w-4 h-4" /> Thông tin Doanh nghiệp vay
                </div>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
                  <div>
                    <span className="text-muted">Tên doanh nghiệp:</span>
                    <p className="font-semibold text-heading text-sm mt-0.5">
                      {detail.company.company_name}
                    </p>
                  </div>
                  <div>
                    <span className="text-muted">Mã số thuế:</span>
                    <p className="font-mono text-body font-medium mt-0.5">
                      {detail.company.tax_code}
                    </p>
                  </div>
                  <div>
                    <span className="text-muted">Vốn điều lệ:</span>
                    <p className="font-semibold text-body mt-0.5">
                      {detail.company.charter_capital
                        ? formatCurrencyFull(detail.company.charter_capital)
                        : 'Chưa cập nhật'}
                    </p>
                  </div>
                  <div>
                    <span className="text-muted">Đại diện pháp luật:</span>
                    <p className="text-body mt-0.5">
                      {detail.company.legal_representative || 'Chưa cập nhật'}
                    </p>
                  </div>
                  <div>
                    <span className="text-muted">Ngành nghề kinh doanh:</span>
                    <p className="text-body mt-0.5">{detail.company.industry || 'Chưa cập nhật'}</p>
                  </div>
                  <div>
                    <span className="text-muted">Địa chỉ trụ sở:</span>
                    <p className="text-body mt-0.5 text-[11px]">
                      {detail.company.business_address || 'Chưa cập nhật'}
                    </p>
                  </div>
                </div>
              </div>

              {/* 2. Đề nghị cấp tín dụng */}
              <div className="rounded-xl border border-line bg-surface p-4 space-y-3">
                <div className="flex items-center gap-2 text-xs font-bold text-brand uppercase tracking-wide">
                  <Coins className="w-4 h-4" /> Khoản vay đề nghị
                </div>
                <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 text-xs">
                  <div>
                    <span className="text-muted">Số tiền đề nghị:</span>
                    <p className="font-bold text-brand text-base mt-0.5">
                      {formatCurrencyShort(detail.requested_amount)}{' '}
                      <span className="text-xs font-normal text-muted">
                        ({formatCurrencyFull(detail.requested_amount, detail.currency)})
                      </span>
                    </p>
                  </div>
                  <div>
                    <span className="text-muted">Thời hạn cấp tín dụng:</span>
                    <p className="font-semibold text-body mt-0.5">{detail.loan_term_months} tháng</p>
                  </div>
                  <div>
                    <span className="text-muted">Phương thức:</span>
                    <p className="font-semibold text-body mt-0.5">{detail.facility_type}</p>
                  </div>
                </div>
                {detail.loan_purpose && (
                  <div className="pt-2 border-t border-line text-xs">
                    <span className="text-muted">Mục đích vay vốn: </span>
                    <span className="text-body">{detail.loan_purpose}</span>
                  </div>
                )}
                <div className="flex items-center gap-4 text-xs text-muted pt-1">
                  <span>
                    Tài sản đảm bảo:{' '}
                    <strong className={detail.has_collateral ? 'text-brand' : 'text-muted'}>
                      {detail.has_collateral ? 'Có' : 'Không có'}
                    </strong>
                  </span>
                  <span>
                    Số tài liệu hồ sơ: <strong className="text-heading">{detail.source_document_count} tệp</strong>
                  </span>
                </div>
              </div>

              {/* 3. Tình trạng Workspace & Phân công */}
              <div className="rounded-xl border border-line bg-surface p-4 space-y-3">
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2 text-xs font-bold text-brand uppercase tracking-wide">
                    <Layers className="w-4 h-4" /> Trạng thái thẩm định &amp; Workspace
                  </div>
                  <div className="flex items-center gap-2">
                    <span className="text-xs text-muted">Hồ sơ:</span>
                    <span className="px-2.5 py-0.5 rounded text-xs font-bold bg-page text-brand border border-line">
                      {detail.status}
                    </span>
                  </div>
                </div>

                <div className="text-xs space-y-2">
                  <div className="flex justify-between items-center py-1 border-b border-line">
                    <span className="text-muted">Trạng thái:</span>
                    <span className="font-mono text-body">
                      {effectiveWorkspaceId ? (
                        <span className="text-brand font-semibold">
                          {effectiveWorkspaceStatus}
                        </span>
                      ) : (
                        <span className="text-muted italic">Chưa khởi tạo</span>
                      )}
                    </span>
                  </div>
                  <div className="flex justify-between items-center py-1">
                    <span className="text-muted">Chuyên viên phụ trách:</span>
                    <span className="text-body font-semibold">
                      {detail.assigned_analyst_name ? (
                        <span className="text-heading">{detail.assigned_analyst_name}</span>
                      ) : (
                        <span className="text-muted italic">Chưa phân công</span>
                      )}
                    </span>
                  </div>
                </div>

                {/* Chọn chuyên viên phân công trước khi Process */}
                {detail.status !== 'CLOSED' && (
                  <div className="pt-2 border-t border-line space-y-1.5">
                    <label className="block text-xs font-semibold text-heading flex items-center gap-1.5">
                      <UserCheck className="w-3.5 h-3.5 text-brand" />
                      Chỉ định chuyên viên thẩm định (Analyst):
                    </label>
                    <select
                      value={selectedAnalystId}
                      onChange={(e) => setSelectedAnalystId(e.target.value)}
                      disabled={processing}
                      className="w-full px-3 py-2 rounded-lg bg-page border border-line text-xs text-heading focus:outline-none focus:ring-2 focus:ring-brand/30 focus:border-brand"
                    >
                      <option value="">-- Chưa chỉ định (hoặc phân công sau) --</option>
                      {analysts.map((a) => (
                        <option key={a.user_id} value={a.user_id}>
                          {a.username} ({a.email})
                        </option>
                      ))}
                    </select>
                  </div>
                )}
              </div>
            </>
          ) : null}
        </div>

        {/* Footer (Step 17: Click process) */}
        <div className="px-6 py-4 border-t border-line flex items-center justify-between shrink-0 bg-surface">
          <Button variant="ghost" onClick={onClose} disabled={processing}>
            Đóng
          </Button>

          {detail && detail.status !== 'CLOSED' && (
            <button
              type="button"
              onClick={handleProcess}
              disabled={processing || loading}
              className="inline-flex items-center gap-2 px-5 py-2.5 rounded-lg text-sm font-bold bg-brand hover:bg-brand-hover text-brand-foreground transition shadow-2xs disabled:opacity-50 cursor-pointer"
            >
              {processing && <Spinner className="w-4 h-4 text-brand-foreground" />}
              {detail.workspace_id ? 'Cập nhật phân công & Xử lý' : 'Xử lý hồ sơ (Khởi tạo Workspace)'}
            </button>
          )}
        </div>
      </div>
    </div>
  )
}
