import { useCallback, useEffect, useState } from 'react'
import { useNavigate, useParams } from 'react-router'
import { Archive, CheckCircle2, Clock, FileText } from 'lucide-react'
import type { ApplicationStatus } from '@shared/index'
import { Button, ErrorAlert, Spinner } from '@/components/ui/primitives'
import { AdminLayout } from '@/components/layout/AdminLayout'
import { ApplicationDetailView } from '@/components/applications/ApplicationDetailView'
import { ApplicationFilterBar } from '@/components/applications/ApplicationFilterBar'
import { ApplicationTable } from '@/components/applications/ApplicationTable'
import { CloseApplicationModal } from '@/components/applications/CloseApplicationModal'
import { Pagination } from '@/components/ui/Pagination'
import { DEFAULT_PAGE_SIZE } from '@/components/ui/paginationConfig'
import { Toast } from '@/components/ui/Toast'
import { useToast } from '@/hooks/useToast'
import type { CreditApplicationListItem, ListApplicationsParams } from '@/services/applicationsService'
import { applicationsService } from '@/services/applicationsService'

export default function ApplicationsManagementPage() {
  const { applicationId: routeApplicationId } = useParams<{ applicationId: string }>()
  const navigate = useNavigate()
  // Step 2 & 7: Danh sách hồ sơ
  const [items, setItems] = useState<CreditApplicationListItem[]>([])
  const [total, setTotal] = useState(0)
  const [summary, setSummary] = useState({ total: 0, onboarded: 0, processing: 0, closed: 0 })
  const [loading, setLoading] = useState(false)
  const [syncing, setSyncing] = useState(false)
  const [fetchError, setFetchError] = useState('')
  const { toast, showSuccess, showError, dismiss } = useToast()
  const [reloadKey, setReloadKey] = useState(0)

  const [search, setSearch] = useState('')
  const [status, setStatus] = useState<ApplicationStatus | ''>('')
  const [offset, setOffset] = useState(0)
  const [limit, setLimit] = useState<number>(DEFAULT_PAGE_SIZE)

  // Step 9: Select an application -> mở ApplicationDetailView
  const [selectedApp, setSelectedApp] = useState<CreditApplicationListItem | null>(null)
  const [closeTarget, setCloseTarget] = useState<CreditApplicationListItem | null>(null)

  // Step 2: getAllCreditApplication()
  const fetchApplications = useCallback(async (params: ListApplicationsParams) => {
    setLoading(true)
    setFetchError('')
    try {
      const res = await applicationsService.getAllCreditApplication(params)
      setItems(res.items)
      setTotal(res.total)
    } catch {
      setFetchError('Không thể tải danh sách hồ sơ vay. Vui lòng kiểm tra kết nối.')
    } finally {
      setLoading(false)
    }
  }, [])

  const fetchSummary = useCallback(async () => {
    try {
      const [allRes, onboardRes, procRes, closedRes] = await Promise.all([
        applicationsService.getAllCreditApplication({ limit: 1 }),
        applicationsService.getAllCreditApplication({ status: 'ONBOARDED', limit: 1 }),
        applicationsService.getAllCreditApplication({ status: 'IN_PROCESSING', limit: 1 }),
        applicationsService.getAllCreditApplication({ status: 'CLOSED', limit: 1 }),
      ])
      setSummary({
        total: allRes.total,
        onboarded: onboardRes.total,
        processing: procRes.total,
        closed: closedRes.total,
      })
    } catch {
      // Giữ số liệu cũ nếu lỗi mạng tạm thời
    }
  }, [])

  useEffect(() => {
    fetchSummary()
  }, [fetchSummary])

  useEffect(() => {
    fetchApplications({
      search,
      status,
      offset,
      limit,
    })
  }, [search, status, offset, limit, reloadKey, fetchApplications])

  // Lắng nghe sự kiện realtime từ Worker qua SSE (progress, ready, failed)
  useEffect(() => {
    const unsubscribe = applicationsService.subscribeApplicationEvents((event) => {
      if (event.type === 'connected') return

      let matchedCompany = ''
      const applyEventToItem = (item: CreditApplicationListItem): CreditApplicationListItem => {
        const isMatch =
          (event.application_id && item.application_id === event.application_id) ||
          (event.workspace_id && item.workspace_id === event.workspace_id)
        if (!isMatch) return item

        matchedCompany = matchedCompany || item.company_name
        const nextStatus =
          event.type === 'workspace_ready'
            ? 'READY'
            : (event.workspace_status ?? item.workspace_status)

        return {
          ...item,
          workspace_id: event.workspace_id ?? item.workspace_id,
          workspace_status: nextStatus,
          total_documents: event.total_documents ?? item.total_documents,
          indexed_documents: event.indexed_documents ?? item.indexed_documents,
          failed_documents: event.failed_documents ?? item.failed_documents,
          pending_documents: event.pending_documents ?? item.pending_documents,
          processing_step: event.step ?? item.processing_step,
          processing_error:
            event.type === 'workspace_failed'
              ? (event.error_message ?? 'Xử lý tài liệu thất bại.')
              : event.type === 'workspace_ready'
                ? (event.error_message ?? null)
                : (event.error_message !== undefined ? event.error_message : item.processing_error),
        }
      }

      setItems((prevItems) => prevItems.map(applyEventToItem))
      setSelectedApp((prevSelected) => (prevSelected ? applyEventToItem(prevSelected) : prevSelected))

      const label = matchedCompany || event.title || 'hồ sơ vay'
      if (event.type === 'workspace_ready') {
        if (event.has_failures) {
          showSuccess(
            `Hồ sơ ${label} đã sẵn sàng (${event.failed_documents ?? 0} tài liệu lỗi cần kiểm tra).`
          )
        } else {
          showSuccess(`Hồ sơ ${label} đã sẵn sàng thẩm định.`)
        }
      } else if (event.type === 'workspace_failed') {
        setFetchError(
          `${label}: ${event.error_message || 'Không thể xử lý tài liệu của hồ sơ. Vui lòng thử lại.'}`
        )
      }
    })

    return () => {
      unsubscribe()
    }
  }, [showSuccess])

  const handleRefresh = () => {
    fetchSummary()
    setReloadKey((k) => k + 1)
  }

  const handleSyncLos = async () => {
    setSyncing(true)
    setFetchError('')
    try {
      const res = await applicationsService.syncLos()
      showSuccess(res.message || 'Đồng bộ LOS thành công!')
      // Hồ sơ mới nằm ở đầu danh sách: reset tìm kiếm, bộ lọc và về trang 1
      setSearch('')
      setStatus('')
      setOffset(0)
      fetchSummary()
      setReloadKey((k) => k + 1)
    } catch {
      showError('Đồng bộ LOS thất bại. Vui lòng thử lại sau.')
    } finally {
      setSyncing(false)
    }
  }

  return (
    <AdminLayout>
      <div className="max-w-7xl mx-auto space-y-6">
        {/* Page Title gọn sạch */}
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <h1 className="text-[22px] font-semibold tracking-tight font-heading text-heading">
            Hồ sơ vay
          </h1>
        </div>

        {/* Thẻ chỉ số mượn bố cục bản mẫu */}
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
          {[
            {
              label: 'Tổng hồ sơ',
              value: summary.total,
              icon: FileText,
              active: status === '',
              onClick: () => { setStatus(''); setOffset(0) },
            },
            {
              label: 'Chờ tiếp nhận',
              value: summary.onboarded,
              icon: Clock,
              active: status === 'ONBOARDED',
              onClick: () => { setStatus(status === 'ONBOARDED' ? '' : 'ONBOARDED'); setOffset(0) },
            },
            {
              label: 'Đang thẩm định',
              value: summary.processing,
              icon: CheckCircle2,
              active: status === 'IN_PROCESSING',
              onClick: () => { setStatus(status === 'IN_PROCESSING' ? '' : 'IN_PROCESSING'); setOffset(0) },
            },
            {
              label: 'Đã đóng',
              value: summary.closed,
              icon: Archive,
              active: status === 'CLOSED',
              onClick: () => { setStatus(status === 'CLOSED' ? '' : 'CLOSED'); setOffset(0) },
            },
          ].map((card) => {
            const Icon = card.icon
            return (
              <button
                key={card.label}
                type="button"
                onClick={card.onClick}
                className={`text-left rounded-2xl px-5 py-4 border transition-all cursor-pointer flex items-start justify-between gap-3 ${
                  card.active
                    ? 'bg-surface-elevated border-brand ring-1 ring-brand/20 shadow-[0_4px_14px_rgba(27,71,93,0.08)]'
                    : 'bg-surface-elevated border-[#d8e3df] hover:border-[#b5cbc4] shadow-[0_3px_12px_rgba(15,45,59,0.045)]'
                }`}
              >
                <div>
                  <div className="text-[26px] leading-tight font-medium text-heading tabular-nums">
                    {card.value}
                  </div>
                  <div className="text-[13px] text-body mt-1.5">{card.label}</div>
                </div>
                <Icon className="w-5 h-5 stroke-[1.6] text-heading/70 mt-1 shrink-0" />
              </button>
            )
          })}
        </div>

        {/* Error Alert */}
        {fetchError && <ErrorAlert message={fetchError} />}

        {/* Search & Actions Bar matching sketch */}
        <ApplicationFilterBar
          search={search}
          status={status}
          loading={loading}
          onSearchChange={(newSearch) => {
            setSearch(newSearch)
            setOffset(0)
          }}
          onStatusChange={(newStatus) => {
            setStatus(newStatus)
            setOffset(0)
          }}
          onRefresh={handleRefresh}
          onSyncLos={handleSyncLos}
          syncing={syncing}
        />

        {/* Step 8: Display application list */}
        {loading && items.length === 0 ? (
          <div className="py-20 text-center text-muted flex flex-col items-center justify-center gap-3 bg-surface-elevated rounded-xl border border-line shadow-2xs">
            <Spinner />
            <span className="text-sm">Đang tải danh sách hồ sơ vay...</span>
          </div>
        ) : items.length === 0 ? (
          <div className="py-16 text-center rounded-xl border border-line bg-surface-elevated p-8 space-y-3 shadow-2xs">
            <p className="text-heading font-medium">Không tìm thấy hồ sơ vay nào</p>
            <p className="text-xs text-muted">
              Thử thay đổi từ khóa tìm kiếm hoặc nhấn &ldquo;Đồng bộ LOS&rdquo; để nạp hồ sơ từ hệ thống nguồn.
            </p>
            <Button variant="outline" onClick={handleSyncLos} loading={syncing} className="mt-2 text-xs">
              Đồng bộ từ LOS
            </Button>
          </div>
        ) : (
          <div className="space-y-4">
            <ApplicationTable
              items={items}
              offset={offset}
              onSelect={(app) => setSelectedApp(app)} // Step 9: Select a application(applicationId)
              onClose={(app) => setCloseTarget(app)}
            />

            {/* Pagination matching sketch */}
            <Pagination
              total={total}
              offset={offset}
              limit={limit}
              unit="hồ sơ"
              onPageChange={(newOffset) => setOffset(newOffset)}
              onLimitChange={(newLimit) => {
                setLimit(newLimit)
                setOffset(0)
              }}
            />
          </div>
        )}
      </div>

      {/* Step 15-16: :ApplicationDetailView */}
      {(selectedApp || routeApplicationId) && (
        <ApplicationDetailView
          applicationId={selectedApp?.application_id ?? routeApplicationId!}
          initialItem={selectedApp ?? undefined}
          onClose={() => {
            setSelectedApp(null)
            if (routeApplicationId) navigate('/applications', { replace: true })
          }}
          onProcessed={() => {
            handleRefresh()
          }}
        />
      )}

      <Toast toast={toast} onDismiss={dismiss} />

      {/* Modal Đóng hồ sơ */}
      {closeTarget && (
        <CloseApplicationModal
          application={closeTarget}
          onClose={() => setCloseTarget(null)}
          onSuccess={() => {
            setCloseTarget(null)
            showSuccess('Đã đóng hồ sơ vay.')
            handleRefresh()
          }}
        />
      )}
    </AdminLayout>
  )
}
