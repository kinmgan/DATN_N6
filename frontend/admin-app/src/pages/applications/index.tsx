import { useCallback, useEffect, useState } from 'react'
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

  // Lắng nghe sự kiện realtime từ Worker qua SSE khi xử lý xong hồ sơ (CREATED -> READY)
  useEffect(() => {
    const unsubscribe = applicationsService.subscribeApplicationEvents((event) => {
      if (event.type !== 'workspace_ready') return

      let matchedCompany = ''
      setItems((prevItems) =>
        prevItems.map((item) => {
          const isMatch =
            (event.application_id && item.application_id === event.application_id) ||
            (event.workspace_id && item.workspace_id === event.workspace_id)
          if (isMatch) {
            matchedCompany = item.company_name
            return {
              ...item,
              workspace_id: event.workspace_id ?? item.workspace_id,
              workspace_status: 'READY',
            }
          }
          return item
        })
      )

      setSelectedApp((prevSelected) => {
        if (!prevSelected) return prevSelected
        const isMatch =
          (event.application_id && prevSelected.application_id === event.application_id) ||
          (event.workspace_id && prevSelected.workspace_id === event.workspace_id)
        if (!isMatch) return prevSelected
        matchedCompany = matchedCompany || prevSelected.company_name
        return {
          ...prevSelected,
          workspace_id: event.workspace_id ?? prevSelected.workspace_id,
          workspace_status: 'READY',
        }
      })

      const label = matchedCompany || event.title || event.application_id || 'hồ sơ vay'
      setSuccessMessage(
        `Cập nhật realtime: Worker đã xử lý xong hồ sơ (${label}) — Workspace đã sẵn sàng (READY)!`
      )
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
      {selectedApp && (
        <ApplicationDetailView
          applicationId={selectedApp.application_id}
          initialItem={selectedApp}
          onClose={() => setSelectedApp(null)}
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
            setSuccessMessage('Hồ sơ vay đã được đóng (CLOSED).')
            handleRefresh()
          }}
        />
      )}
    </AdminLayout>
  )
}
