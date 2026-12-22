import { useCallback, useEffect, useMemo, useState } from 'react'
import {
  AlertCircle,
  BookOpen,
  Calendar,
  CheckCircle2,
  ChevronRight,
  Clock,
  Cpu,
  FileText,
  History,
  Quote,
  Search,
  User,
  X,
} from 'lucide-react'
import type {
  KbAuditFilter,
  KbAuditSummary,
  KbAuditVersionDetail,
  KbAuditVersionItem,
  KbAuditVersionListResponse,
  KbEffectiveStatus,
} from '@shared/index'
import { auditService } from '@/services/auditService'
import { getErrorMessage } from '@/lib/api-client'

interface KbAuditTabProps {
  refreshSignal: number
  exportSignal: number
  onLoadingChange: (loading: boolean) => void
  onError: (message: string | null) => void
}

const EFFECTIVE_BADGE: Record<
  KbEffectiveStatus,
  { label: string; cls: string; dot: string }
> = {
  ACTIVE: {
    label: 'Đang áp dụng',
    cls: 'bg-[#ecfdf5] text-[#047857] border-[#bbf7d0]',
    dot: 'bg-[#10b981]',
  },
  SUPERSEDED: {
    label: 'Bản cũ',
    cls: 'bg-[#f4f6f8] text-[#475569] border-[#dce3e8]',
    dot: 'bg-[#94a3b8]',
  },
  EXPIRED: {
    label: 'Hết hiệu lực',
    cls: 'bg-[#fff1f2] text-[#be123c] border-[#fecdd3]',
    dot: 'bg-[#f43f5e]',
  },
  UPCOMING: {
    label: 'Chưa hiệu lực',
    cls: 'bg-[#fffbeb] text-[#b45309] border-[#fde68a]',
    dot: 'bg-[#f59e0b]',
  },
}

const PROCESSING_META: Record<
  string,
  { label: string; textCls: string; icon: 'ok' | 'pending' | 'err' }
> = {
  INDEXED: { label: 'Đã lập chỉ mục', textCls: 'text-[#047857]', icon: 'ok' },
  PENDING: { label: 'Chờ xử lý', textCls: 'text-[#b45309]', icon: 'pending' },
  TEXT_EXTRACTED: { label: 'Đã bóc tách', textCls: 'text-[#0369a1]', icon: 'pending' },
  FAILED: { label: 'Lỗi xử lý', textCls: 'text-[#be123c]', icon: 'err' },
}

function fmtDateTime(iso: string | null | undefined): string {
  if (!iso) return '—'
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return iso
  return d.toLocaleString('vi-VN', {
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  })
}

function fmtShortDate(iso: string | null | undefined): string {
  if (!iso) return '—'
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return iso
  return d.toLocaleDateString('vi-VN', {
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
  })
}

function fmtDate(iso: string | null | undefined): string {
  if (!iso) return 'Không giới hạn'
  const [y, m, d] = iso.split('-')
  return y && m && d ? `${d}/${m}/${y}` : iso
}

/** Rút gọn tên danh mục: bỏ mã kỹ thuật trong ngoặc như "(03_methodology_playbooks)" */
function cleanCategoryTitle(raw: string): string {
  return raw.replace(/\s*\([a-z0-9_-]+\)\s*$/i, '').trim() || raw
}

function fmtBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`
}

export function KbAuditTab({
  refreshSignal,
  exportSignal,
  onLoadingChange,
  onError,
}: KbAuditTabProps) {
  const [filter, setFilter] = useState<KbAuditFilter>({
    sort: 'desc',
    offset: 0,
    limit: 50,
  })
  const [searchInput, setSearchInput] = useState('')
  const [data, setData] = useState<KbAuditVersionListResponse | null>(null)
  const [summary, setSummary] = useState<KbAuditSummary | null>(null)
  const [loading, setLoading] = useState(false)

  // Detail drawer state
  const [selectedId, setSelectedId] = useState<string | null>(null)
  const [detail, setDetail] = useState<KbAuditVersionDetail | null>(null)
  const [detailLoading, setDetailLoading] = useState(false)

  const fetchAll = useCallback(
    async (f: KbAuditFilter) => {
      setLoading(true)
      onLoadingChange(true)
      onError(null)
      try {
        const [listRes, sumRes] = await Promise.all([
          auditService.listKbVersions(f),
          auditService.getKbSummary(f),
        ])
        setData(listRes)
        setSummary(sumRes)
      } catch (e: unknown) {
        onError(getErrorMessage(e, 'Không thể tải nhật ký kiểm toán Kho tri thức'))
      } finally {
        setLoading(false)
        onLoadingChange(false)
      }
    },
    [onError, onLoadingChange],
  )

  useEffect(() => {
    void fetchAll(filter)
  }, [filter, fetchAll, refreshSignal])

  // Debounce search text
  useEffect(() => {
    const t = setTimeout(() => {
      const q = searchInput.trim() || undefined
      setFilter((prev) => (prev.q === q ? prev : { ...prev, q, offset: 0 }))
    }, 300)
    return () => clearTimeout(t)
  }, [searchInput])

  // Export triggered from parent header button
  useEffect(() => {
    if (exportSignal === 0) return
    let cancelled = false
    async function runExport() {
      try {
        const blob = await auditService.exportKbFile({ ...filter, offset: 0 }, 'xlsx')
        if (cancelled) return
        const url = URL.createObjectURL(blob)
        const a = document.createElement('a')
        const today = new Date().toISOString().slice(0, 10)
        a.href = url
        a.download = `kiem-toan-kho-tri-thuc_${today}.xlsx`
        document.body.appendChild(a)
        a.click()
        document.body.removeChild(a)
        URL.revokeObjectURL(url)
      } catch (e: unknown) {
        if (!cancelled) onError(getErrorMessage(e, 'Xuất Excel Kho tri thức thất bại'))
      }
    }
    void runExport()
    return () => {
      cancelled = true
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [exportSignal])

  // Load detail when drawer opens
  useEffect(() => {
    if (!selectedId) {
      setDetail(null)
      return
    }
    let cancelled = false
    setDetailLoading(true)
    auditService
      .getKbVersionDetail(selectedId)
      .then((res) => {
        if (!cancelled) setDetail(res)
      })
      .catch((e: unknown) => {
        if (!cancelled) onError(getErrorMessage(e, 'Không thể tải chi tiết phiên bản KB'))
      })
      .finally(() => {
        if (!cancelled) setDetailLoading(false)
      })
    return () => {
      cancelled = true
    }
  }, [selectedId, onError])

  const total = data?.total ?? 0
  const offset = filter.offset ?? 0
  const limit = filter.limit ?? 50
  const currentPage = Math.floor(offset / limit) + 1
  const totalPages = Math.max(1, Math.ceil(total / limit))

  const maxCitations = useMemo(() => {
    if (!data?.items.length) return 1
    return Math.max(1, ...data.items.map((i) => i.citation_count))
  }, [data])

  const totalVersions = summary?.total_versions ?? 0
  const activeCount = summary?.by_effective_status['ACTIVE'] ?? 0
  const activePct = totalVersions > 0 ? Math.round((activeCount / totalVersions) * 100) : 0
  const citedVersions = summary?.cited_versions ?? 0
  const citedPct = totalVersions > 0 ? Math.round((citedVersions / totalVersions) * 100) : 0

  return (
    <div className="space-y-4">
      {/* KPI Summary Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
        <div className="rounded-lg border border-line bg-surface-elevated p-4 shadow-2xs flex items-start justify-between gap-3">
          <div>
            <div className="text-xs font-medium text-muted">Tổng phiên bản KB</div>
            <div className="mt-1.5 text-2xl font-semibold text-heading tabular-nums">
              {summary?.total_versions ?? '—'}
            </div>
            <div className="mt-1 text-xs text-muted tabular-nums">
              {summary?.total_documents ?? 0} văn bản quy định
            </div>
          </div>
          <div className="w-9 h-9 rounded-md bg-brand/8 text-brand flex items-center justify-center shrink-0">
            <BookOpen className="w-4 h-4" />
          </div>
        </div>

        <div className="rounded-lg border border-line bg-surface-elevated p-4 shadow-2xs">
          <div className="flex items-start justify-between gap-3">
            <div>
              <div className="text-xs font-medium text-muted">Đang áp dụng</div>
              <div className="mt-1.5 flex items-baseline gap-2">
                <span className="text-2xl font-semibold text-[#047857] tabular-nums">
                  {activeCount}
                </span>
                <span className="text-xs font-medium text-muted tabular-nums">{activePct}%</span>
              </div>
            </div>
            <div className="w-9 h-9 rounded-md bg-[#ecfdf5] text-[#047857] flex items-center justify-center shrink-0">
              <CheckCircle2 className="w-4 h-4" />
            </div>
          </div>
          <div className="mt-2.5 h-1.5 w-full rounded-sm bg-[#e6edf0] overflow-hidden">
            <div
              className="h-full bg-[#10b981] transition-all"
              style={{ width: `${activePct}%` }}
            />
          </div>
          <div className="mt-1.5 text-[11px] text-muted tabular-nums">
            {summary?.by_effective_status['UPCOMING'] ?? 0} chờ hiệu lực ·{' '}
            {summary?.by_effective_status['EXPIRED'] ?? 0} hết hạn
          </div>
        </div>

        <div className="rounded-lg border border-line bg-surface-elevated p-4 shadow-2xs flex items-start justify-between gap-3">
          <div>
            <div className="text-xs font-medium text-muted">Phiên bản cũ</div>
            <div className="mt-1.5 text-2xl font-semibold text-heading tabular-nums">
              {summary?.by_effective_status['SUPERSEDED'] ?? 0}
            </div>
            <div className="mt-1 text-xs text-muted">Lưu đối chiếu lịch sử</div>
          </div>
          <div className="w-9 h-9 rounded-md bg-surface text-muted flex items-center justify-center shrink-0">
            <History className="w-4 h-4" />
          </div>
        </div>

        <div className="rounded-lg border border-line bg-surface-elevated p-4 shadow-2xs">
          <div className="flex items-start justify-between gap-3">
            <div>
              <div className="text-xs font-medium text-muted">Lượt Agent trích dẫn</div>
              <div className="mt-1.5 flex items-baseline gap-2">
                <span className="text-2xl font-semibold text-heading tabular-nums">
                  {summary?.total_citations ?? 0}
                </span>
                <span className="text-xs text-muted tabular-nums">
                  {citedVersions}/{totalVersions} bản
                </span>
              </div>
            </div>
            <div className="w-9 h-9 rounded-md bg-brand/8 text-brand flex items-center justify-center shrink-0">
              <Quote className="w-4 h-4" />
            </div>
          </div>
          <div className="mt-2.5 h-1.5 w-full rounded-sm bg-[#e6edf0] overflow-hidden">
            <div
              className="h-full bg-brand transition-all"
              style={{ width: `${citedPct}%` }}
            />
          </div>
          <div className="mt-1.5 text-[11px] text-muted tabular-nums">
            Độ phủ trích dẫn {citedPct}%
          </div>
        </div>
      </div>

      {/* Filter Bar */}
      <div className="rounded-lg border border-line bg-surface-elevated p-3 shadow-2xs flex flex-wrap items-center gap-2.5">
        <div className="relative flex-1 min-w-[220px]">
          <Search className="w-4 h-4 text-muted absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            value={searchInput}
            onChange={(e) => setSearchInput(e.target.value)}
            placeholder="Tìm theo tên văn bản, phiên bản hoặc danh mục..."
            className="w-full pl-9 pr-3 py-1.5 text-sm rounded-md border border-line bg-surface text-heading placeholder:text-muted focus:outline-none focus:ring-2 focus:ring-brand/20 focus:border-brand"
          />
        </div>

        <select
          value={filter.effective_status ?? ''}
          onChange={(e) =>
            setFilter((prev) => ({
              ...prev,
              effective_status: (e.target.value || undefined) as KbEffectiveStatus | undefined,
              offset: 0,
            }))
          }
          className="px-3 py-1.5 text-sm rounded-md border border-line bg-surface text-heading focus:outline-none focus:ring-2 focus:ring-brand/20 focus:border-brand cursor-pointer"
        >
          <option value="">Tất cả hiệu lực</option>
          <option value="ACTIVE">Đang áp dụng</option>
          <option value="SUPERSEDED">Bản cũ</option>
          <option value="UPCOMING">Chưa hiệu lực</option>
          <option value="EXPIRED">Hết hiệu lực</option>
        </select>

        <select
          value={filter.processing_status ?? ''}
          onChange={(e) =>
            setFilter((prev) => ({
              ...prev,
              processing_status: e.target.value || undefined,
              offset: 0,
            }))
          }
          className="px-3 py-1.5 text-sm rounded-md border border-line bg-surface text-heading focus:outline-none focus:ring-2 focus:ring-brand/20 focus:border-brand cursor-pointer"
        >
          <option value="">Tất cả xử lý</option>
          <option value="INDEXED">Đã lập chỉ mục</option>
          <option value="PENDING">Chờ xử lý</option>
          <option value="FAILED">Lỗi xử lý</option>
        </select>

        <button
          type="button"
          onClick={() =>
            setFilter((prev) => ({ ...prev, cited_only: !prev.cited_only, offset: 0 }))
          }
          className={`inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium rounded-md border transition cursor-pointer ${
            filter.cited_only
              ? 'bg-brand/10 text-brand border-brand/40'
              : 'bg-surface text-body border-line hover:text-heading'
          }`}
        >
          <Quote className="w-3.5 h-3.5" />
          Đã được trích dẫn
        </button>

        {(filter.q || filter.effective_status || filter.processing_status || filter.cited_only) && (
          <button
            type="button"
            onClick={() => {
              setSearchInput('')
              setFilter({ sort: 'desc', offset: 0, limit: 50 })
            }}
            className="text-xs text-muted hover:text-heading underline cursor-pointer ml-auto"
          >
            Xóa bộ lọc
          </button>
        )}
      </div>

      {/* Table */}
      <div className="editorial-panel overflow-x-auto">
        <table className="editorial-table text-left">
          <thead>
            <tr>
              <th>Văn bản</th>
              <th className="text-center w-24">Phiên bản</th>
              <th className="w-44">Hiệu lực</th>
              <th className="w-40">Trạng thái</th>
              <th className="w-40">Agent trích dẫn</th>
              <th className="text-right w-40">Cập nhật</th>
              <th className="w-8" />
            </tr>
          </thead>
          <tbody>
            {loading && !data ? (
              <tr>
                <td colSpan={7} className="py-12 text-center text-muted">
                  Đang tải lịch sử phiên bản Kho tri thức...
                </td>
              </tr>
            ) : !data || data.items.length === 0 ? (
              <tr>
                <td colSpan={7} className="py-12 text-center text-muted">
                  Không có phiên bản Kho tri thức nào khớp bộ lọc.
                </td>
              </tr>
            ) : (
              data.items.map((item: KbAuditVersionItem) => {
                const eff = EFFECTIVE_BADGE[item.effective_status]
                const proc = PROCESSING_META[item.processing_status] ?? {
                  label: item.processing_status,
                  textCls: 'text-muted',
                  icon: 'pending' as const,
                }
                const isLatest = item.version_number === item.latest_version_number
                const citeBarPct =
                  item.citation_count > 0
                    ? Math.max(8, Math.round((item.citation_count / maxCitations) * 100))
                    : 0
                const categoryClean = cleanCategoryTitle(item.category_title)

                return (
                  <tr
                    key={item.version_id}
                    onClick={() => setSelectedId(item.version_id)}
                    className="cursor-pointer group"
                  >
                    <td>
                      <div className="flex items-start gap-2.5">
                        <div className="w-7 h-7 rounded bg-surface border border-line text-brand flex items-center justify-center shrink-0 mt-0.5">
                          <FileText className="w-3.5 h-3.5" />
                        </div>
                        <div className="min-w-0">
                          <div className="font-medium text-heading group-hover:text-brand transition line-clamp-1">
                            {item.title}
                          </div>
                          <div className="mt-1 flex items-center gap-2">
                            <span
                              className="inline-block max-w-[260px] truncate px-1.5 py-0.5 rounded bg-surface text-[11px] text-muted"
                              title={item.category_title}
                            >
                              {categoryClean}
                            </span>
                          </div>
                        </div>
                      </div>
                    </td>

                    <td className="text-center whitespace-nowrap">
                      <span
                        className={`inline-flex items-center px-2 py-0.5 rounded text-xs font-mono font-semibold tabular-nums border ${
                          isLatest
                            ? 'bg-brand/8 text-brand border-brand/25'
                            : 'bg-surface text-muted border-line'
                        }`}
                      >
                        v{item.version_number}
                        <span className="font-normal opacity-65">/{item.latest_version_number}</span>
                      </span>
                    </td>

                    <td
                      className="text-xs text-body whitespace-nowrap tabular-nums"
                      title={`Từ ${fmtDate(item.effective_date)} — Đến ${fmtDate(item.expiry_date)}`}
                    >
                      <div className="inline-flex items-center gap-1.5">
                        <Calendar className="w-3.5 h-3.5 text-muted shrink-0" />
                        <span>{fmtDate(item.effective_date)}</span>
                        <span className="text-muted">→</span>
                        <span className="text-muted">
                          {item.expiry_date ? fmtDate(item.expiry_date) : '∞'}
                        </span>
                      </div>
                    </td>

                    <td className="whitespace-nowrap">
                      <div className="flex flex-col items-start gap-1">
                        <span
                          className={`inline-flex items-center gap-1.5 px-2 py-0.5 rounded text-xs font-medium border whitespace-nowrap ${eff.cls}`}
                        >
                          <span className={`w-1.5 h-1.5 rounded-full shrink-0 ${eff.dot}`} />
                          {eff.label}
                        </span>
                        <span
                          className={`inline-flex items-center gap-1 text-[11px] ${proc.textCls}`}
                        >
                          {proc.icon === 'ok' ? (
                            <CheckCircle2 className="w-3 h-3 shrink-0" />
                          ) : proc.icon === 'err' ? (
                            <AlertCircle className="w-3 h-3 shrink-0" />
                          ) : (
                            <Clock className="w-3 h-3 shrink-0" />
                          )}
                          {proc.label}
                        </span>
                      </div>
                    </td>

                    <td className="whitespace-nowrap">
                      <div className="flex items-center gap-2.5">
                        <span
                          className={`min-w-[2ch] text-right font-semibold tabular-nums ${
                            item.citation_count > 0 ? 'text-heading' : 'text-muted/60'
                          }`}
                        >
                          {item.citation_count}
                        </span>
                        <div className="flex-1 max-w-[84px] h-1.5 rounded-sm bg-[#e6edf0] overflow-hidden">
                          {citeBarPct > 0 && (
                            <div
                              className="h-full bg-brand rounded-sm"
                              style={{ width: `${citeBarPct}%` }}
                            />
                          )}
                        </div>
                      </div>
                      {item.last_cited_at && (
                        <div
                          className="text-[11px] text-muted mt-1 tabular-nums"
                          title={`Trích dẫn gần nhất: ${fmtDateTime(item.last_cited_at)}`}
                        >
                          Gần nhất {fmtShortDate(item.last_cited_at)}
                        </div>
                      )}
                    </td>

                    <td className="text-right text-xs whitespace-nowrap">
                      <div className="text-body tabular-nums">{fmtDateTime(item.updated_at)}</div>
                      <div className="inline-flex items-center justify-end gap-1 text-[11px] text-muted mt-0.5">
                        {item.updated_by?.username ? (
                          <>
                            <User className="w-3 h-3 shrink-0" />
                            <span>{item.updated_by.username}</span>
                          </>
                        ) : (
                          <>
                            <Cpu className="w-3 h-3 shrink-0" />
                            <span>Hệ thống</span>
                          </>
                        )}
                      </div>
                    </td>

                    <td className="text-right">
                      <ChevronRight className="w-4 h-4 text-muted/40 group-hover:text-brand transition inline-block" />
                    </td>
                  </tr>
                )
              })
            )}
          </tbody>
        </table>

        {/* Pagination */}
        {total > 0 && (
          <div className="px-4 py-3 border-t border-line flex items-center justify-between text-xs text-muted">
            <span className="tabular-nums">
              Hiển thị {offset + 1}–{Math.min(offset + limit, total)} / {total} phiên bản
            </span>
            <div className="flex items-center gap-2">
              <button
                type="button"
                disabled={offset <= 0}
                onClick={() =>
                  setFilter((prev) => ({ ...prev, offset: Math.max(0, offset - limit) }))
                }
                className="px-2.5 py-1 rounded border border-line bg-surface text-heading disabled:opacity-40 cursor-pointer"
              >
                Trước
              </button>
              <span className="tabular-nums">
                Trang {currentPage}/{totalPages}
              </span>
              <button
                type="button"
                disabled={offset + limit >= total}
                onClick={() => setFilter((prev) => ({ ...prev, offset: offset + limit }))}
                className="px-2.5 py-1 rounded border border-line bg-surface text-heading disabled:opacity-40 cursor-pointer"
              >
                Sau
              </button>
            </div>
          </div>
        )}
      </div>

      {/* Detail Drawer */}
      {selectedId && (
        <div
          className="fixed inset-0 z-50 flex justify-end bg-black/35 backdrop-blur-[1px]"
          onClick={() => setSelectedId(null)}
        >
          <div
            className="w-full max-w-xl bg-surface-elevated h-full shadow-2xl border-l border-line flex flex-col overflow-hidden"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="px-5 py-4 border-b border-line flex items-start justify-between gap-3">
              <div>
                <h2 className="text-base font-semibold text-heading">
                  Chi tiết kiểm toán phiên bản KB
                </h2>
                <p className="text-xs text-muted mt-0.5 font-mono">{selectedId}</p>
              </div>
              <button
                type="button"
                onClick={() => setSelectedId(null)}
                className="p-1.5 rounded-md text-muted hover:text-heading hover:bg-surface cursor-pointer"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <div className="flex-1 overflow-y-auto p-5 space-y-5">
              {detailLoading || !detail ? (
                <div className="py-12 text-center text-sm text-muted">Đang tải chi tiết...</div>
              ) : (
                <>
                  {/* Metadata */}
                  <div className="rounded-lg border border-line bg-surface p-4 space-y-2.5 text-sm">
                    <div className="font-semibold text-heading text-base">{detail.title}</div>
                    <div className="flex flex-wrap items-center gap-2">
                      <span
                        className={`inline-flex items-center gap-1.5 px-2 py-0.5 rounded text-xs font-medium border whitespace-nowrap ${EFFECTIVE_BADGE[detail.effective_status].cls}`}
                      >
                        <span
                          className={`w-1.5 h-1.5 rounded-full shrink-0 ${EFFECTIVE_BADGE[detail.effective_status].dot}`}
                        />
                        {EFFECTIVE_BADGE[detail.effective_status].label}
                      </span>
                      <span className="inline-flex items-center px-2 py-0.5 rounded text-xs font-mono font-medium border border-line bg-surface-elevated text-heading">
                        v{detail.version_number} / v{detail.latest_version_number}
                      </span>
                      <span className="text-xs text-muted">{detail.category_title}</span>
                    </div>

                    <div className="grid grid-cols-2 gap-2 pt-2 border-t border-line text-xs">
                      <div>
                        <span className="text-muted">Hiệu lực từ: </span>
                        <span className="text-heading font-medium">
                          {fmtDate(detail.effective_date)}
                        </span>
                      </div>
                      <div>
                        <span className="text-muted">Hết hiệu lực: </span>
                        <span className="text-heading font-medium">
                          {fmtDate(detail.expiry_date)}
                        </span>
                      </div>
                      <div>
                        <span className="text-muted">Dung lượng / Trang: </span>
                        <span className="text-heading font-medium">
                          {fmtBytes(detail.file_size_bytes)}
                          {detail.page_count != null ? ` · ${detail.page_count} trang` : ''}
                        </span>
                      </div>
                      <div>
                        <span className="text-muted">Cập nhật: </span>
                        <span className="text-heading font-medium">
                          {fmtDateTime(detail.updated_at)}
                        </span>
                      </div>
                      <div className="col-span-2">
                        <span className="text-muted">Người cập nhật: </span>
                        <span className="text-heading font-medium">
                          {detail.updated_by?.username ?? 'Hệ thống / Seed'}
                        </span>
                      </div>
                      <div className="col-span-2">
                        <span className="text-muted">SHA-256: </span>
                        <span className="font-mono text-[11px] text-heading break-all">
                          {detail.content_hash}
                        </span>
                      </div>
                    </div>
                  </div>

                  {/* Agent Citations Trace */}
                  <div className="space-y-2.5">
                    <div className="flex items-center justify-between">
                      <h3 className="text-sm font-semibold text-heading flex items-center gap-1.5">
                        <FileText className="w-4 h-4 text-brand" />
                        Truy vết AI Agent trích dẫn ({detail.citation_count})
                      </h3>
                      {detail.citation_count > detail.citations.length && (
                        <span className="text-xs text-muted">
                          Hiển thị {detail.citations.length} lượt gần nhất
                        </span>
                      )}
                    </div>

                    {detail.citations.length === 0 ? (
                      <div className="rounded-lg border border-dashed border-line p-4 text-xs text-muted text-center">
                        Chưa có lượt AI Agent nào trích dẫn phiên bản này.
                      </div>
                    ) : (
                      <div className="space-y-2.5">
                        {detail.citations.map((c) => (
                          <div
                            key={c.citation_id}
                            className="rounded-lg border border-line bg-surface p-3 space-y-1.5 text-xs"
                          >
                            <div className="flex items-center justify-between gap-2">
                              <span className="font-medium text-heading truncate">
                                {c.company_name
                                  ? `${c.company_name}${c.tax_code ? ` (${c.tax_code})` : ''}`
                                  : `Run ${c.run_id.slice(0, 8)}`}
                              </span>
                              <span className="text-muted shrink-0 flex items-center gap-1">
                                <Clock className="w-3 h-3" />
                                {fmtDateTime(c.cited_at)}
                              </span>
                            </div>
                            {c.user_query && (
                              <div className="text-muted line-clamp-2">
                                <span className="font-medium text-heading">Câu hỏi: </span>
                                {c.user_query}
                              </div>
                            )}
                            <blockquote className="pl-2.5 border-l-2 border-brand/50 text-heading/90 italic line-clamp-3">
                              “{c.quote_snippet}”
                            </blockquote>
                            <div className="flex items-center gap-3 text-[11px] text-muted">
                              {c.page_number != null && <span>Trang {c.page_number}</span>}
                              <span className="font-mono">Run: {c.run_id.slice(0, 8)}</span>
                            </div>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                </>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
