/**
 * Trang Nhật ký Kiểm toán — /audit
 *
 * Layout:
 *   Header: "Nhật ký Kiểm toán" + badge 🔒 + [Làm mới] [Xuất Excel]
 *   <AuditSummaryCards filter={filter} />
 *   <AuditFilterBar filter={filter} onChange={...} />
 *   <AuditLogTable ... />
 *   <AuditLogDetailDrawer ... />
 *
 * State management:
 *   - filter ↔ URL query string (useSearchParams)
 *   - Đổi filter → reset offset về 0
 *   - listLogs fetch khi filter thay đổi
 *   - Export Excel: modal chọn khoảng thời gian → auditService.exportFile() → blob URL → auto download
 */

import { useCallback, useEffect, useRef, useState } from 'react'
import { useSearchParams } from 'react-router'
import { BookOpen, Database, Download, RefreshCw } from 'lucide-react'
import type { AuditLogFilter, AuditLogItem, AuditLogListResponse } from '@shared/index'
import { AdminLayout } from '@/components/layout/AdminLayout'
import { AuditFilterBar } from '@/components/audit/AuditFilterBar'
import { AuditExportModal } from '@/components/audit/AuditExportModal'
import { AuditLogDetailDrawer } from '@/components/audit/AuditLogDetailDrawer'
import { AuditLogTable } from '@/components/audit/AuditLogTable'
import { AuditSummaryCards } from '@/components/audit/AuditSummaryCards'
import { KbAuditTab } from '@/components/audit/KbAuditTab'
import { auditService } from '@/services/auditService'
import { getErrorMessage } from '@/lib/api-client'

type AuditTab = 'external' | 'kb'

// ─── URL ↔ Filter helpers ──────────────────────────────────────────────────────

function filterFromParams(params: URLSearchParams): AuditLogFilter {
  return {
    since:        params.get('since')       ?? undefined,
    until:        params.get('until')       ?? undefined,
    actor_type:   (params.get('actor_type') as AuditLogFilter['actor_type']) ?? undefined,
    user_id:      params.get('user_id')     ?? undefined,
    workspace_id: params.get('workspace_id') ?? undefined,
    workspace_q:  params.get('workspace_q') ?? undefined,
    lookup_key:   params.get('lookup_key')  ?? undefined,
    run_id:       params.get('run_id')      ?? undefined,
    sort:         (params.get('sort') as 'asc' | 'desc') ?? 'desc',
    offset:       params.get('offset') ? Number(params.get('offset')) : 0,
    limit:        params.get('limit')  ? Number(params.get('limit'))  : 50,
    system_codes: params.getAll('system_codes[]').length
      ? params.getAll('system_codes[]')
      : undefined,
    statuses: params.getAll('statuses[]').length
      ? (params.getAll('statuses[]') as AuditLogFilter['statuses'])
      : undefined,
  }
}

function filterToParams(filter: AuditLogFilter): URLSearchParams {
  const p = new URLSearchParams()
  if (filter.since)        p.set('since', filter.since)
  if (filter.until)        p.set('until', filter.until)
  if (filter.actor_type)   p.set('actor_type', filter.actor_type)
  if (filter.user_id)      p.set('user_id', filter.user_id)
  if (filter.workspace_id) p.set('workspace_id', filter.workspace_id)
  if (filter.workspace_q)  p.set('workspace_q', filter.workspace_q)
  if (filter.lookup_key)   p.set('lookup_key', filter.lookup_key)
  if (filter.run_id)       p.set('run_id', filter.run_id)
  if (filter.sort && filter.sort !== 'desc') p.set('sort', filter.sort)
  if (filter.offset)       p.set('offset', String(filter.offset))
  if (filter.limit && filter.limit !== 50)   p.set('limit', String(filter.limit))
  filter.system_codes?.forEach((c) => p.append('system_codes[]', c))
  filter.statuses?.forEach((s) => p.append('statuses[]', s))
  return p
}

/** Default filter: 7 ngày gần nhất, sort desc, 50/page */
function defaultFilter(): AuditLogFilter {
  const now = new Date()
  const today = now.toISOString().slice(0, 10)
  const d7 = new Date(now); d7.setDate(d7.getDate() - 6)
  const since7 = d7.toISOString().slice(0, 10)
  return {
    since: `${since7}T00:00:00`,
    until: `${today}T23:59:59`,
    sort: 'desc',
    offset: 0,
    limit: 50,
  }
}

// ─── Page ─────────────────────────────────────────────────────────────────────

export default function AuditLogsPage() {
  const [searchParams, setSearchParams] = useSearchParams()

  const [activeTab, setActiveTab] = useState<AuditTab>(() =>
    searchParams.get('tab') === 'kb' ? 'kb' : 'external',
  )
  const [kbLoading, setKbLoading] = useState(false)
  const [kbRefreshSignal, setKbRefreshSignal] = useState(0)
  const [kbExportSignal, setKbExportSignal] = useState(0)

  // Khởi tạo filter từ URL hoặc default
  const [filter, setFilter] = useState<AuditLogFilter>(() => {
    const fromUrl = filterFromParams(searchParams)
    // Nếu URL không có since/until → dùng default 7 ngày
    return fromUrl.since ? fromUrl : defaultFilter()
  })

  // Data state
  const [data, setData] = useState<AuditLogListResponse | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [exporting, setExporting] = useState(false)
  const [exportOpen, setExportOpen] = useState(false)

  // Drawer
  const [selectedItem, setSelectedItem] = useState<AuditLogItem | null>(null)

  // Ref để tránh re-render không cần thiết khi sync URL
  const isFirstRender = useRef(true)

  // ── Fetch ──────────────────────────────────────────────────────────────────

  const fetchLogs = useCallback(async (f: AuditLogFilter) => {
    setLoading(true)
    setError(null)
    try {
      const res = await auditService.listLogs(f)
      setData(res)
    } catch (e: unknown) {
      setError(getErrorMessage(e, 'Không thể tải nhật ký kiểm toán'))
    } finally {
      setLoading(false)
    }
  }, [])

  // Fetch khi filter thay đổi (chỉ khi đang ở tab external)
  useEffect(() => {
    if (activeTab === 'external') {
      void fetchLogs(filter)
    }
  }, [activeTab, filter, fetchLogs])

  // Sync filter & tab → URL (bỏ qua lần render đầu để tránh double push)
  useEffect(() => {
    if (isFirstRender.current) { isFirstRender.current = false; return }
    const next = activeTab === 'kb' ? new URLSearchParams({ tab: 'kb' }) : filterToParams(filter)
    setSearchParams(next, { replace: true })
  }, [activeTab, filter, setSearchParams])

  // ── Handlers ──────────────────────────────────────────────────────────────

  function handleTabChange(tab: AuditTab) {
    setError(null)
    setActiveTab(tab)
  }

  function handleFilterChange(patch: Partial<AuditLogFilter>) {
    setFilter((prev) => ({ ...prev, ...patch }))
  }

  function handleClearFilter() {
    setFilter(defaultFilter())
  }

  function handleRefresh() {
    if (activeTab === 'kb') {
      setKbRefreshSignal((n) => n + 1)
    } else {
      void fetchLogs(filter)
    }
  }

  function handlePageChange(offset: number) {
    setFilter((prev) => ({ ...prev, offset }))
  }

  async function handleExport(since: string, until: string) {
    setExporting(true)
    try {
      const blob = await auditService.exportFile(
        { ...filter, since: `${since}T00:00:00`, until: `${until}T23:59:59`, offset: 0 },
        'xlsx',
      )
      const url = URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = url
      a.download = `nhat-ky-kiem-toan_${since}_${until}.xlsx`
      document.body.appendChild(a)
      a.click()
      document.body.removeChild(a)
      URL.revokeObjectURL(url)
      setExportOpen(false)
    } catch (e: unknown) {
      setError(getErrorMessage(e, 'Xuất Excel thất bại'))
    } finally {
      setExporting(false)
    }
  }

  // ── Render ────────────────────────────────────────────────────────────────

  return (
    <AdminLayout>
      <div className="max-w-7xl mx-auto space-y-5">

        {/* Header */}
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <h1 className="text-[22px] font-semibold tracking-tight font-heading text-heading">
            Nhật ký kiểm toán
          </h1>
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={handleRefresh}
              disabled={activeTab === 'kb' ? kbLoading : loading}
              title="Làm mới"
              className="inline-flex items-center justify-center px-3 py-2 rounded-full text-sm font-medium border border-line bg-surface-elevated text-heading hover:bg-surface transition shadow-2xs disabled:opacity-50 cursor-pointer"
            >
              <RefreshCw
                className={`w-4 h-4 ${(activeTab === 'kb' ? kbLoading : loading) ? 'animate-spin text-brand' : 'text-muted'}`}
              />
            </button>
            <button
              type="button"
              onClick={() => {
                if (activeTab === 'kb') {
                  setKbExportSignal((n) => n + 1)
                } else {
                  setExportOpen(true)
                }
              }}
              disabled={activeTab === 'kb' ? kbLoading : loading}
              className="inline-flex items-center gap-2 px-4 py-2 rounded-full text-sm font-medium bg-brand text-brand-foreground hover:bg-brand-hover transition shadow-2xs disabled:opacity-50 cursor-pointer"
            >
              <Download className="w-4 h-4" />
              Xuất Excel
            </button>
          </div>
        </div>

        {/* Tab Switcher */}
        <div className="border-b border-line flex items-center gap-1">
          <button
            type="button"
            onClick={() => handleTabChange('external')}
            className={`inline-flex items-center gap-2 px-4 py-2.5 text-sm font-medium border-b-2 transition cursor-pointer ${
              activeTab === 'external'
                ? 'border-brand text-brand'
                : 'border-transparent text-muted hover:text-heading'
            }`}
          >
            <Database className="w-4 h-4" />
            Truy vấn hệ thống ngoài
          </button>
          <button
            type="button"
            onClick={() => handleTabChange('kb')}
            className={`inline-flex items-center gap-2 px-4 py-2.5 text-sm font-medium border-b-2 transition cursor-pointer ${
              activeTab === 'kb'
                ? 'border-brand text-brand'
                : 'border-transparent text-muted hover:text-heading'
            }`}
          >
            <BookOpen className="w-4 h-4" />
            Kho tri thức (KB)
          </button>
        </div>

        {/* Error alert */}
        {error && (
          <div className="rounded-lg bg-red-50 border border-red-200 text-red-700 text-sm px-4 py-3 flex items-center justify-between">
            <span>{error}</span>
            <button
              type="button"
              onClick={() => setError(null)}
              className="text-red-400 hover:text-red-700 ml-4 cursor-pointer"
            >
              ✕
            </button>
          </div>
        )}

        {activeTab === 'kb' ? (
          <KbAuditTab
            refreshSignal={kbRefreshSignal}
            exportSignal={kbExportSignal}
            onLoadingChange={setKbLoading}
            onError={setError}
          />
        ) : (
          <>
            {/* KPI Summary Cards */}
            <AuditSummaryCards filter={filter} />

            {/* Filter Bar */}
            <AuditFilterBar
              filter={filter}
              onChange={handleFilterChange}
            />

            {/* Log Table */}
            <AuditLogTable
              data={data}
              loading={loading}
              error={error}
              filter={filter}
              onRetry={handleRefresh}
              onClearFilter={handleClearFilter}
              onRowClick={(item) => setSelectedItem(item)}
              onPageChange={handlePageChange}
            />
          </>
        )}

      </div>

      {exportOpen && (
        <AuditExportModal
          initialSince={filter.since}
          initialUntil={filter.until}
          exporting={exporting}
          onClose={() => setExportOpen(false)}
          onExport={(s, e) => void handleExport(s, e)}
        />
      )}

      {/* Detail Drawer */}
      <AuditLogDetailDrawer
        item={selectedItem}
        onClose={() => setSelectedItem(null)}
      />
    </AdminLayout>
  )
}
