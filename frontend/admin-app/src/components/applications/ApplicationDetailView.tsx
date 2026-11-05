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

  const item = detail || initialItem

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/75 backdrop-blur-xs">
      <div className="w-full max-w-2xl max-h-[90vh] flex flex-col rounded-2xl bg-zinc-900 border border-zinc-800 shadow-2xl overflow-hidden animate-in fade-in zoom-in-95 duration-150">
        {/* Header */}
        <div className="px-6 py-4 border-b border-zinc-800 flex items-center justify-between shrink-0 bg-zinc-900/90">
          <div className="flex items-center gap-3">
            <div className="p-2.5 rounded-lg bg-blue-950 text-blue-400 border border-blue-900">
              <FileText className="w-5 h-5" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h3 className="font-bold text-zinc-100 text-base">Chi tiết hồ sơ đề nghị cấp tín dụng</h3>
                {item && (
                  <span className="px-2 py-0.5 rounded text-xs font-mono font-bold bg-zinc-800 text-blue-400 border border-zinc-700 break-all">
                    {item.application_id}
                  </span>
                )}
              </div>
              <p className="text-xs text-zinc-400">
                Thành phần: <code className="text-blue-300">:ApplicationDetailView</code>
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="p-1.5 rounded-lg text-zinc-400 hover:text-zinc-100 hover:bg-zinc-800 transition"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Body (Step 16: Display application details) */}
        <div className="flex-1 overflow-y-auto p-6 space-y-6">
          {error && <ErrorAlert message={error} />}
          {processError && <ErrorAlert message={processError} />}

          {/* Step 31: Display process result banner if processed */}
          {processResult && (
            <div className="p-4 rounded-xl bg-emerald-950/60 border border-emerald-800 text-emerald-200 text-xs space-y-2 animate-in fade-in duration-200">
              <div className="flex items-center gap-2 text-sm font-bold text-emerald-400">
                <CheckCircle2 className="w-5 h-5" />
                <span>Khởi tạo Workspace thành công!</span>
              </div>
              <p className="text-zinc-300 leading-relaxed">{processResult.message}</p>
              <div className="pt-2 border-t border-emerald-900/60 grid grid-cols-2 gap-2 font-mono text-[11px]">
                <div>
                  <span className="text-zinc-400">Trạng thái hồ sơ: </span>
                  <span className="text-amber-400 font-bold">{processResult.application_status}</span>
                </div>
                <div>
                  <span className="text-zinc-400">Trạng thái Workspace: </span>
                  <span className="text-blue-400 font-bold">{processResult.workspace_status}</span>
                </div>
                <div>
                  <span className="text-zinc-400">Workspace ID: </span>
                  <span className="text-zinc-300">{processResult.workspace_id}</span>
                </div>
                {processResult.assigned_analyst_name && (
                  <div>
                    <span className="text-zinc-400">Chuyên viên phụ trách: </span>
                    <span className="text-emerald-300 font-bold">
                      {processResult.assigned_analyst_name}
                    </span>
                  </div>
                )}
              </div>
            </div>
          )}

          {loading && !detail ? (
            <div className="py-16 text-center text-zinc-400 flex flex-col items-center justify-center gap-2">
              <Spinner />
              <span className="text-xs">Đang tải chi tiết hồ sơ...</span>
            </div>
          ) : detail ? (
            <>
              {/* 1. Thông tin doanh nghiệp */}
              <div className="rounded-xl border border-zinc-800 bg-zinc-850/60 p-4 space-y-3">
                <div className="flex items-center gap-2 text-xs font-bold text-blue-400 uppercase tracking-wide">
                  <Building2 className="w-4 h-4" /> Thông tin Doanh nghiệp vay
                </div>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
                  <div>
                    <span className="text-zinc-400">Tên doanh nghiệp:</span>
                    <p className="font-semibold text-zinc-100 text-sm mt-0.5">
                      {detail.company.company_name}
                    </p>
                  </div>
                  <div>
                    <span className="text-zinc-400">Mã số thuế:</span>
                    <p className="font-mono text-zinc-200 font-medium mt-0.5">
                      {detail.company.tax_code}
                    </p>
                  </div>
                  <div>
                    <span className="text-zinc-400">Vốn điều lệ:</span>
                    <p className="font-semibold text-zinc-200 mt-0.5">
                      {detail.company.charter_capital
                        ? formatCurrencyFull(detail.company.charter_capital)
                        : 'Chưa cập nhật'}
                    </p>
                  </div>
                  <div>
                    <span className="text-zinc-400">Đại diện pháp luật:</span>
                    <p className="text-zinc-200 mt-0.5">
                      {detail.company.legal_representative || 'Chưa cập nhật'}
                    </p>
                  </div>
                  <div>
                    <span className="text-zinc-400">Ngành nghề kinh doanh:</span>
                    <p className="text-zinc-200 mt-0.5">{detail.company.industry || 'Chưa cập nhật'}</p>
                  </div>
                  <div>
                    <span className="text-zinc-400">Địa chỉ trụ sở:</span>
                    <p className="text-zinc-300 mt-0.5 text-[11px]">
                      {detail.company.business_address || 'Chưa cập nhật'}
                    </p>
                  </div>
                </div>
              </div>

              {/* 2. Đề nghị cấp tín dụng */}
              <div className="rounded-xl border border-zinc-800 bg-zinc-850/60 p-4 space-y-3">
                <div className="flex items-center gap-2 text-xs font-bold text-blue-400 uppercase tracking-wide">
                  <Coins className="w-4 h-4" /> Khoản vay đề nghị
                </div>
                <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 text-xs">
                  <div>
                    <span className="text-zinc-400">Số tiền đề nghị:</span>
                    <p className="font-bold text-blue-400 text-base mt-0.5">
                      {formatCurrencyShort(detail.requested_amount)}{' '}
                      <span className="text-xs font-normal text-zinc-400">
                        ({formatCurrencyFull(detail.requested_amount, detail.currency)})
                      </span>
                    </p>
                  </div>
                  <div>
                    <span className="text-zinc-400">Thời hạn cấp tín dụng:</span>
                    <p className="font-semibold text-zinc-200 mt-0.5">{detail.loan_term_months} tháng</p>
                  </div>
                  <div>
                    <span className="text-zinc-400">Phương thức:</span>
                    <p className="font-semibold text-zinc-200 mt-0.5">{detail.facility_type}</p>
                  </div>
                </div>
                {detail.loan_purpose && (
                  <div className="pt-2 border-t border-zinc-800 text-xs">
                    <span className="text-zinc-400">Mục đích vay vốn: </span>
                    <span className="text-zinc-200">{detail.loan_purpose}</span>
                  </div>
                )}
                <div className="flex items-center gap-4 text-xs text-zinc-400 pt-1">
                  <span>
                    Tài sản đảm bảo:{' '}
                    <strong className={detail.has_collateral ? 'text-emerald-400' : 'text-zinc-400'}>
                      {detail.has_collateral ? 'Có' : 'Không có'}
                    </strong>
                  </span>
                  <span>
                    Số tài liệu hồ sơ: <strong>{detail.source_document_count} tệp</strong>
                  </span>
                </div>
              </div>

              {/* 3. Tình trạng Workspace & Phân công */}
              <div className="rounded-xl border border-zinc-800 bg-zinc-850/60 p-4 space-y-3">
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2 text-xs font-bold text-blue-400 uppercase tracking-wide">
                    <Layers className="w-4 h-4" /> Trạng thái thẩm định & Workspace
                  </div>
                  <div className="flex items-center gap-2">
                    <span className="text-xs text-zinc-400">Hồ sơ:</span>
                    <span className="px-2.5 py-0.5 rounded text-xs font-bold bg-zinc-800 text-amber-300 border border-zinc-700">
                      {detail.status}
                    </span>
                  </div>
                </div>

                <div className="text-xs space-y-2">
                  <div className="flex justify-between items-center py-1 border-b border-zinc-800">
                    <span className="text-zinc-400">Workspace thẩm định:</span>
                    <span className="font-mono text-zinc-200">
                      {detail.workspace_id ? (
                        <span className="text-blue-400">
                          {detail.workspace_id} ({detail.workspace_status})
                        </span>
                      ) : (
                        <span className="text-zinc-500 italic">Chưa khởi tạo</span>
                      )}
                    </span>
                  </div>
                  <div className="flex justify-between items-center py-1">
                    <span className="text-zinc-400">Chuyên viên phụ trách:</span>
                    <span className="text-zinc-200 font-semibold">
                      {detail.assigned_analyst_name ? (
                        <span className="text-emerald-400">{detail.assigned_analyst_name}</span>
                      ) : (
                        <span className="text-zinc-500 italic">Chưa phân công</span>
                      )}
                    </span>
                  </div>
                </div>

                {/* Chọn chuyên viên phân công trước khi Process */}
                {detail.status !== 'CLOSED' && (
                  <div className="pt-2 border-t border-zinc-800 space-y-1.5">
                    <label className="block text-xs font-semibold text-zinc-300 flex items-center gap-1.5">
                      <UserCheck className="w-3.5 h-3.5 text-blue-400" />
                      Chỉ định chuyên viên thẩm định (Analyst):
                    </label>
                    <select
                      value={selectedAnalystId}
                      onChange={(e) => setSelectedAnalystId(e.target.value)}
                      disabled={processing}
                      className="w-full px-3 py-2 rounded-lg bg-zinc-800 border border-zinc-700 text-xs text-zinc-100 focus:outline-none focus:ring-2 focus:ring-blue-500"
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
        <div className="px-6 py-4 border-t border-zinc-800 flex items-center justify-between shrink-0 bg-zinc-900/90">
          <Button variant="ghost" onClick={onClose} disabled={processing}>
            Đóng
          </Button>

          {detail && detail.status !== 'CLOSED' && (
            <button
              type="button"
              onClick={handleProcess}
              disabled={processing || loading}
              className="inline-flex items-center gap-2 px-5 py-2.5 rounded-lg text-sm font-bold bg-blue-600 hover:bg-blue-500 text-white transition shadow-md disabled:opacity-50"
            >
              {processing && <Spinner className="w-4 h-4 text-white" />}
              {detail.workspace_id ? 'Cập nhật phân công & Xử lý' : 'Xử lý hồ sơ (Khởi tạo Workspace)'}
            </button>
          )}
        </div>
      </div>
    </div>
  )
}
