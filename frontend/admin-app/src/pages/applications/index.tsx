import { useCallback, useEffect, useState } from 'react'
import { useNavigate, useParams } from 'react-router'
import type { ApplicationStatus } from '@shared/index'
import { Button, ErrorAlert, Spinner } from '@/components/ui/primitives'
import { AdminLayout } from '@/components/layout/AdminLayout'
import { ApplicationDetailView } from '@/components/applications/ApplicationDetailView'
import { ApplicationFilterBar } from '@/components/applications/ApplicationFilterBar'
import { ApplicationPagination } from '@/components/applications/ApplicationPagination'
import { ApplicationTable } from '@/components/applications/ApplicationTable'
import { CloseApplicationModal } from '@/components/applications/CloseApplicationModal'
import type { CreditApplicationListItem, ListApplicationsParams } from '@/services/applicationsService'
import { applicationsService } from '@/services/applicationsService'

export default function ApplicationsManagementPage() {
  const { applicationId: routeApplicationId } = useParams<{ applicationId: string }>()
  const navigate = useNavigate()
  // Step 2 & 7: Danh sách hồ sơ
  const [items, setItems] = useState<CreditApplicationListItem[]>([])
  const [total, setTotal] = useState(0)
  const [loading, setLoading] = useState(false)
  const [syncing, setSyncing] = useState(false)
  const [fetchError, setFetchError] = useState('')
  const [successMessage, setSuccessMessage] = useState('')

  const [search, setSearch] = useState('')
  const [status, setStatus] = useState<ApplicationStatus | ''>('')
  const [offset, setOffset] = useState(0)
  const limit = 10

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

  useEffect(() => {
    fetchApplications({
      search,
      status,
      offset,
      limit,
    })
  }, [search, status, offset, fetchApplications])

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
          setSuccessMessage(
            `Hồ sơ ${label} đã sẵn sàng (${event.indexed_documents ?? 0}/${event.total_documents ?? 0} tài liệu hoàn tất, ${event.failed_documents ?? 0} tài liệu lỗi cần kiểm tra).`
          )
        } else {
          setSuccessMessage(`Hồ sơ ${label} đã sẵn sàng thẩm định.`)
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
  }, [])

  const handleRefresh = () => {
    fetchApplications({ search, status, offset, limit })
  }

  const handleSyncLos = async () => {
    setSyncing(true)
    setSuccessMessage('')
    setFetchError('')
    try {
      const res = await applicationsService.syncLos()
      setSuccessMessage(res.message || 'Đồng bộ LOS thành công!')
      handleRefresh()
    } catch {
      setFetchError('Đồng bộ LOS thất bại. Vui lòng thử lại sau.')
    } finally {
      setSyncing(false)
    }
  }

  return (
    <AdminLayout>
      <div className="max-w-7xl mx-auto space-y-6">
        {/* Page Title: Danh sách hồ sơ vay */}
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 border-b border-line pb-4">
          <div>
            <h1 className="text-2xl font-bold tracking-tight font-heading text-heading">
              Danh sách hồ sơ vay
            </h1>
            
          </div>
        </div>

        {/* Success Alert */}
        {successMessage && (
          <div className="p-3.5 rounded-xl bg-brand/10 border border-brand/30 text-xs text-heading flex items-center justify-between">
            <span>✓ {successMessage}</span>
            <button
              type="button"
              onClick={() => setSuccessMessage('')}
              className="text-muted hover:text-heading"
            >
              ✕
            </button>
          </div>
        )}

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
          <div className="py-20 text-center text-muted flex flex-col items-center justify-center gap-3 bg-surface rounded-xl border border-line">
            <Spinner />
            <span className="text-sm">Đang tải danh sách hồ sơ vay...</span>
          </div>
        ) : items.length === 0 ? (
          <div className="py-16 text-center rounded-xl border border-line bg-surface p-8 space-y-3">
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
            <ApplicationPagination
              total={total}
              offset={offset}
              limit={limit}
              onPageChange={(newOffset) => setOffset(newOffset)}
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

      {/* Modal Đóng hồ sơ */}
      {closeTarget && (
        <CloseApplicationModal
          application={closeTarget}
          onClose={() => setCloseTarget(null)}
          onSuccess={() => {
            setCloseTarget(null)
            setSuccessMessage('Đã đóng hồ sơ vay.')
            handleRefresh()
          }}
        />
      )}
    </AdminLayout>
  )
}
