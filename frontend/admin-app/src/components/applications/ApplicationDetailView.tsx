import { useCallback, useEffect, useState } from 'react'
import {
  AlertTriangle,
  Building2,
  CheckCircle2,
  Coins,
  FileText,
  Layers,
  RefreshCw,
  UserCheck,
  X,
} from 'lucide-react'
import { Button, ErrorAlert, Spinner } from '@/components/ui/primitives'
import type {
  ApplicationDocumentItem,
  CreditApplicationDetail,
  CreditApplicationListItem,
  ProcessResult,
} from '@/services/applicationsService'
import { applicationsService } from '@/services/applicationsService'
import type { UsersOut } from '@/services/usersService'
import { usersService } from '@/services/usersService'
import { formatCurrencyFull } from './ApplicationTable'

interface ApplicationDetailViewProps {
  applicationId: string
  initialItem?: CreditApplicationListItem
  onClose: () => void
  onProcessed?: () => void
}

const APP_STATUS_LABEL: Record<string, string> = {
  ONBOARDED: 'Chờ tiếp nhận',
  IN_PROCESSING: 'Đang thẩm định',
  CLOSED: 'Đã đóng',
}

const WORKSPACE_STATUS_LABEL: Record<string, string> = {
  CREATED: 'Đang chuẩn bị',
  READY: 'Sẵn sàng',
  CLOSED: 'Đã đóng',
}

function renderDocStatusBadge(doc: ApplicationDocumentItem) {
  if (doc.status === 'INDEXED') {
    return (
      <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-medium bg-brand/10 text-brand border border-brand/30">
        ✓ Hoàn tất {doc.page_count ? `(${doc.page_count} tr)` : ''}
      </span>
    )
  }
  if (doc.status === 'FAILED') {
    return (
      <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-medium bg-red-500/10 text-red-600 border border-red-500/30">
        ✕ Lỗi đọc tệp
      </span>
    )
  }
  if (doc.status === 'TEXT_EXTRACTED') {
    return (
      <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-medium bg-amber-500/10 text-amber-600 border border-amber-500/30">
        <span className="w-1.5 h-1.5 rounded-full bg-amber-500 animate-pulse" />
        Đang phân tích {doc.page_count ? `(${doc.page_count} tr)` : ''}
      </span>
    )
  }
  return (
    <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-medium bg-amber-500/10 text-amber-600 border border-amber-500/30">
      <span className="w-1.5 h-1.5 rounded-full bg-amber-500 animate-pulse" />
      Chờ xử lý
    </span>
  )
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
  const [retrying, setRetrying] = useState(false)
  const [retryingDocId, setRetryingDocId] = useState<string | null>(null)
  const [processError, setProcessError] = useState('')
  const [retryFeedback, setRetryFeedback] = useState('')
  const [assignSuccess, setAssignSuccess] = useState('')
  const [confirmAction, setConfirmAction] = useState<'change' | 'revoke' | null>(null)
  const [analystsLoaded, setAnalystsLoaded] = useState(false)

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

  const totalDocs =
    initialItem?.total_documents ?? detail?.total_documents ?? detail?.source_document_count ?? 0
  const indexedDocs = initialItem?.indexed_documents ?? detail?.indexed_documents ?? 0
  const failedDocs = initialItem?.failed_documents ?? detail?.failed_documents ?? 0
  const pendingDocs =
    initialItem?.pending_documents ??
    detail?.pending_documents ??
    Math.max(0, totalDocs - indexedDocs - failedDocs)
  const processedDocs = Math.min(totalDocs, indexedDocs + failedDocs)
  const progressPercent = totalDocs > 0 ? Math.round((processedDocs / totalDocs) * 100) : 0
  const currentStep = initialItem?.processing_step ?? detail?.processing_step ?? null
  const currentError = initialItem?.processing_error ?? detail?.processing_error ?? null

  const fetchDetail = useCallback(
    async (silent = false) => {
      if (!silent) {
        setLoading(true)
        setError('')
      }
      try {
        const data = await applicationsService.getApplicationDetails(applicationId)
        setDetail(data)
        if (!silent && data.assigned_analyst_id) {
          setSelectedAnalystId(data.assigned_analyst_id)
        }
      } catch {
        if (!silent) setError('Không thể tải chi tiết hồ sơ vay.')
      } finally {
        if (!silent) setLoading(false)
      }
    },
    [applicationId]
  )

  // 1. Tải chi tiết hồ sơ (Step 10: getApplicationDetails)
  useEffect(() => {
    void fetchDetail(false)
  }, [fetchDetail])

  // Tự động đồng bộ lại danh sách tài liệu khi có tín hiệu SSE mới từ initialItem
  useEffect(() => {
    if (!initialItem) return
    void fetchDetail(true)
  }, [
    initialItem?.workspace_status,
    initialItem?.indexed_documents,
    initialItem?.failed_documents,
    initialItem?.pending_documents,
    fetchDetail,
  ])

  // Tải danh sách Analyst để phân công
  useEffect(() => {
    let mounted = true
    async function loadAnalysts() {
      try {
        const res = await usersService.list({ role: 'ANALYST', is_active: true, limit: 50 })
        if (mounted) setAnalysts(res.items)
      } catch {
        // Có thể phân công sau
      } finally {
        if (mounted) setAnalystsLoaded(true)
      }
    }
    loadAnalysts()
    return () => {
      mounted = false
    }
  }, [])

  // 2. Thao tác xử lý hồ sơ hoặc cập nhật phân công
  const executeAssignOrRevoke = async () => {
    setProcessing(true)
    setProcessError('')
    setAssignSuccess('')
    setConfirmAction(null)
    try {
      const res = selectedAnalystId
        ? await applicationsService.assignAnalyst(applicationId, selectedAnalystId)
        : await applicationsService.revokeAnalyst(applicationId)
      setAssignSuccess(res.message)
      await fetchDetail(true)
      onProcessed?.()
    } catch {
      setProcessError('Không thể cập nhật phân công chuyên viên. Vui lòng thử lại.')
    } finally {
      setProcessing(false)
    }
  }

  const handleProcess = async () => {
    if (detail?.workspace_id) {
      const currentAnalystId = detail.assigned_analyst_id ?? ''
      if (currentAnalystId && !selectedAnalystId) {
        setConfirmAction('revoke')
        return
      }
      if (currentAnalystId && selectedAnalystId && currentAnalystId !== selectedAnalystId) {
        setConfirmAction('change')
        return
      }
      await executeAssignOrRevoke()
      return
    }

    setProcessing(true)
    setProcessError('')
    setRetryFeedback('')
    setAssignSuccess('')
    try {
      const result = await applicationsService.processApplication(
        applicationId,
        selectedAnalystId || undefined
      )
      setProcessResult(result)
      await fetchDetail(true)
      onProcessed?.()
    } catch {
      setProcessError('Xảy ra lỗi khi xử lý hồ sơ. Vui lòng thử lại.')
    } finally {
      setProcessing(false)
    }
  }

  // 3. Thao tác thử lại (Retry / Re-sync) khi Worker gặp lỗi
  const handleRetry = async (docId?: string) => {
    if (docId) {
      setRetryingDocId(docId)
    } else {
      setRetrying(true)
    }
    setProcessError('')
    setRetryFeedback('')
    try {
      const res = await applicationsService.retryProcessing(applicationId, docId)
      setRetryFeedback(res.message)
      await fetchDetail(true)
      onProcessed?.()
    } catch {
      setProcessError('Không thể kích hoạt xử lý lại tài liệu. Vui lòng thử lại sau.')
    } finally {
      setRetrying(false)
      setRetryingDocId(null)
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
          {assignSuccess && (
            <div className="p-3.5 rounded-xl bg-brand/10 border border-brand/30 text-xs text-heading flex items-center gap-2 animate-in fade-in duration-200">
              <CheckCircle2 className="w-4 h-4 text-brand shrink-0" />
              <span>{assignSuccess}</span>
            </div>
          )}

          {isRealtimeReady && (
            <div className="p-3.5 rounded-xl bg-brand/10 border border-brand/30 text-xs text-heading flex items-center gap-2 animate-in fade-in duration-200">
              <CheckCircle2 className="w-4 h-4 text-brand shrink-0" />
              <span>Hoàn tất xử lý tài liệu. Không gian thẩm định đã sẵn sàng.</span>
            </div>
          )}

          {/* Step 31: Display process result banner if processed */}
          {processResult && !isRealtimeReady && (
            <div className="p-3.5 rounded-xl bg-brand/10 border border-brand/30 text-xs text-heading flex items-center gap-2 animate-in fade-in duration-200">
              <CheckCircle2 className="w-4 h-4 text-brand shrink-0" />
              <span>
                {effectiveWorkspaceStatus === 'READY'
                  ? 'Không gian thẩm định đã sẵn sàng.'
                  : processResult.message || 'Đã tiếp nhận hồ sơ và bắt đầu xử lý tài liệu.'}
              </span>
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
                    <span className="text-muted">Mã CIF:</span>
                    <p className="font-mono text-body font-medium mt-0.5">
                      {detail.company.cif_code || '-'}
                    </p>
                  </div>
                  {detail.company.charter_capital != null && (
                    <div>
                      <span className="text-muted">Vốn điều lệ:</span>
                      <p className="font-semibold text-body mt-0.5">
                        {formatCurrencyFull(detail.company.charter_capital)}
                      </p>
                    </div>
                  )}
                  {detail.company.legal_representative && (
                    <div>
                      <span className="text-muted">Đại diện pháp luật:</span>
                      <p className="text-body mt-0.5">{detail.company.legal_representative}</p>
                    </div>
                  )}
                  {detail.company.industry && (
                    <div>
                      <span className="text-muted">Ngành nghề kinh doanh:</span>
                      <p className="text-body mt-0.5">{detail.company.industry}</p>
                    </div>
                  )}
                  {detail.company.business_address && (
                    <div>
                      <span className="text-muted">Địa chỉ trụ sở:</span>
                      <p className="text-body mt-0.5 text-[11px]">
                        {detail.company.business_address}
                      </p>
                    </div>
                  )}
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
                      {formatCurrencyFull(detail.requested_amount, detail.currency)}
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
                </div>
              </div>

              {/* 3. Tình trạng thẩm định & Phân công */}
              <div className="rounded-xl border border-line bg-surface p-4 space-y-3">
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2 text-xs font-bold text-brand uppercase tracking-wide">
                    <Layers className="w-4 h-4" /> Trạng thái thẩm định
                  </div>
                  <span className="px-2.5 py-0.5 rounded text-xs font-semibold bg-page text-brand border border-line">
                    {APP_STATUS_LABEL[detail.status] ?? detail.status}
                  </span>
                </div>

                <div className="text-xs space-y-2">
                  <div className="flex justify-between items-center py-1 border-b border-line">
                    <span className="text-muted">Tình trạng chuẩn bị hồ sơ:</span>
                    <span className="text-body">
                      {effectiveWorkspaceId ? (
                        <span className="text-brand font-semibold">
                          {WORKSPACE_STATUS_LABEL[effectiveWorkspaceStatus ?? ''] ?? effectiveWorkspaceStatus}
                        </span>
                      ) : (
                        <span className="text-muted italic">Chưa khởi tạo</span>
                      )}
                    </span>
                  </div>
                  {detail.status === 'CLOSED' && (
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
                  )}
                </div>

                {/* Thanh tiến trình chuẩn bị tài liệu & Cảnh báo lỗi / Retry */}
                {effectiveWorkspaceId && (
                  <div className="pt-2 border-t border-line space-y-2.5">
                    <div className="flex items-center justify-between text-xs">
                      <span className="font-semibold text-heading">Tiến độ xử lý tài liệu:</span>
                      <span className="text-body">
                        {indexedDocs}/{totalDocs} hoàn tất
                        {failedDocs > 0 ? ` • ${failedDocs} lỗi` : ''}
                        {pendingDocs > 0 ? ` • ${pendingDocs} đang xử lý` : ''} ({progressPercent}%)
                      </span>
                    </div>

                    <div className="w-full h-2 rounded-full bg-page border border-line overflow-hidden">
                      <div
                        className={`h-full transition-all duration-300 ${
                          failedDocs > 0 && indexedDocs === 0
                            ? 'bg-red-500'
                            : failedDocs > 0
                              ? 'bg-amber-500'
                              : 'bg-brand'
                        }`}
                        style={{ width: `${Math.max(progressPercent, pendingDocs > 0 ? 8 : 0)}%` }}
                      />
                    </div>

                    {currentStep && (
                      <div className="text-[11px] text-muted">{currentStep}</div>
                    )}

                    {currentError && (
                      <div className="p-2.5 rounded-lg bg-red-500/10 border border-red-500/30 text-red-600 text-xs flex items-start justify-between gap-2">
                        <div className="flex items-start gap-2">
                          <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" />
                          <span>{currentError}</span>
                        </div>
                        {detail.status !== 'CLOSED' && (
                          <button
                            type="button"
                            onClick={() => handleRetry()}
                            disabled={retrying}
                            className="shrink-0 inline-flex items-center gap-1 px-2.5 py-1 rounded bg-red-600 text-white text-[11px] font-semibold hover:bg-red-700 transition disabled:opacity-50 cursor-pointer"
                          >
                            <RefreshCw className={`w-3 h-3 ${retrying ? 'animate-spin' : ''}`} />
                            Thử lại tất cả
                          </button>
                        )}
                      </div>
                    )}

                    {retryFeedback && (
                      <div className="p-2.5 rounded-lg bg-brand/10 border border-brand/30 text-brand text-xs">
                        ✓ {retryFeedback}
                      </div>
                    )}
                  </div>
                )}

                {/* Danh sách tài liệu nguồn & trạng thái */}
                {detail.documents && detail.documents.length > 0 && (
                  <div className="pt-2 border-t border-line space-y-2">
                    <div className="flex items-center justify-between">
                      <span className="text-xs font-semibold text-heading">
                        Tài liệu hồ sơ ({detail.documents.length} tệp)
                      </span>
                      {effectiveWorkspaceId && !currentError && detail.status !== 'CLOSED' && (
                        <button
                          type="button"
                          onClick={() => handleRetry()}
                          disabled={retrying}
                          className="inline-flex items-center gap-1 text-[11px] font-semibold text-brand hover:underline disabled:opacity-50 cursor-pointer"
                        >
                          <RefreshCw className={`w-3 h-3 ${retrying ? 'animate-spin' : ''}`} />
                          Đồng bộ lại
                        </button>
                      )}
                    </div>

                    <div className="divide-y divide-line rounded-lg border border-line bg-page max-h-48 overflow-y-auto">
                      {detail.documents.map((doc) => (
                        <div key={doc.doc_id} className="p-2.5 text-xs space-y-1">
                          <div className="flex items-center justify-between gap-2">
                            <div className="min-w-0">
                              <p className="font-medium text-heading truncate" title={doc.doc_title}>
                                {doc.doc_title}
                              </p>
                              {doc.document_type && (
                                <p className="text-[10px] text-muted truncate">
                                  {doc.document_type}
                                </p>
                              )}
                            </div>
                            <div className="flex items-center gap-2 shrink-0">
                              {renderDocStatusBadge(doc)}
                              {effectiveWorkspaceId && doc.status === 'FAILED' && detail.status !== 'CLOSED' && (
                                <button
                                  type="button"
                                  onClick={() => handleRetry(doc.doc_id)}
                                  disabled={retryingDocId === doc.doc_id || retrying}
                                  className="inline-flex items-center gap-1 px-2 py-0.5 rounded bg-brand text-brand-foreground text-[10px] font-semibold hover:bg-brand-hover transition disabled:opacity-50 cursor-pointer"
                                  title="Xử lý lại tài liệu này"
                                >
                                  <RefreshCw
                                    className={`w-2.5 h-2.5 ${retryingDocId === doc.doc_id ? 'animate-spin' : ''}`}
                                  />
                                  Thử lại
                                </button>
                              )}
                            </div>
                          </div>
                          {doc.error_message && (
                            <p className="text-[11px] text-red-600 bg-red-500/5 px-2 py-1 rounded border border-red-500/20">
                              {doc.error_message}
                            </p>
                          )}
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                {/* Chọn chuyên viên phân công trước khi Process */}
                {detail.status !== 'CLOSED' && (
                  <div className="pt-2 border-t border-line space-y-1.5">
                    <label className="block text-xs font-semibold text-heading flex items-center gap-1.5">
                      <UserCheck className="w-3.5 h-3.5 text-brand" />
                      Chuyên viên thẩm định:
                    </label>
                    <select
                      value={selectedAnalystId}
                      onChange={(e) => {
                        setSelectedAnalystId(e.target.value)
                        setConfirmAction(null)
                      }}
                      disabled={processing}
                      className="w-full px-3 py-2 rounded-lg bg-page border border-line text-xs text-heading focus:outline-none focus:ring-2 focus:ring-brand/30 focus:border-brand"
                    >
                      <option value="">-- Chưa chỉ định (phân công sau) --</option>
                      {analysts.map((a) => (
                        <option key={a.user_id} value={a.user_id}>
                          {a.username} ({a.email})
                        </option>
                      ))}
                    </select>
                    {analystsLoaded && analysts.length === 0 && (
                      <p className="text-[11px] text-amber-600 bg-amber-500/10 border border-amber-500/30 rounded-lg px-2.5 py-1.5">
                        Không tìm thấy chuyên viên hợp lệ đang hoạt động.
                      </p>
                    )}
                    {confirmAction && (
                      <div className="p-3 rounded-lg bg-amber-500/10 border border-amber-500/30 text-xs space-y-2">
                        <p className="text-heading font-medium">
                          {confirmAction === 'revoke'
                            ? `Gỡ phân công ${detail.assigned_analyst_name ?? ''}? Quyền xem hồ sơ sẽ bị thu hồi.`
                            : `Chuyển hồ sơ từ ${detail.assigned_analyst_name ?? ''} sang ${analysts.find((a) => a.user_id === selectedAnalystId)?.username ?? 'chuyên viên mới'}?`}
                        </p>
                        <div className="flex items-center gap-2 justify-end">
                          <button
                            type="button"
                            onClick={() => setConfirmAction(null)}
                            disabled={processing}
                            className="px-3 py-1 rounded border border-line bg-page text-heading hover:bg-surface transition cursor-pointer"
                          >
                            Hủy
                          </button>
                          <button
                            type="button"
                            onClick={executeAssignOrRevoke}
                            disabled={processing}
                            className="px-3 py-1 rounded bg-brand text-brand-foreground font-semibold hover:bg-brand-hover transition cursor-pointer"
                          >
                            Xác nhận
                          </button>
                        </div>
                      </div>
                    )}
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
              {detail.workspace_id ? 'Cập nhật phân công' : 'Tiếp nhận & Xử lý hồ sơ'}
            </button>
          )}
        </div>
      </div>
    </div>
  )
}
