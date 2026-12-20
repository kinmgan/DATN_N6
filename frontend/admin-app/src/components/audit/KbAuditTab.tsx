import { useCallback, useEffect, useState } from 'react'
import {
  BookOpen,
  CheckCircle2,
  Clock,
  FileText,
  History,
  Quote,
  Search,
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
  { label: string; cls: string }
> = {
  ACTIVE: {
    label: 'Đang áp dụng',
    cls: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  },
  SUPERSEDED: {
    label: 'Bản cũ (Audit)',
    cls: 'bg-slate-100 text-slate-600 border-slate-200',
  },
  EXPIRED: {
    label: 'Hết hiệu lực',
    cls: 'bg-red-50 text-red-700 border-red-200',
  },
  UPCOMING: {
    label: 'Chưa hiệu lực',
    cls: 'bg-amber-50 text-amber-700 border-amber-200',
  },
}

const PROCESSING_BADGE: Record<string, { label: string; cls: string }> = {
  INDEXED: { label: 'Đã lập chỉ mục', cls: 'bg-emerald-50 text-emerald-700 border-emerald-200' },
  PENDING: { label: 'Chờ xử lý', cls: 'bg-amber-50 text-amber-700 border-amber-200' },
  TEXT_EXTRACTED: { label: 'Đã bóc tách', cls: 'bg-blue-50 text-blue-700 border-blue-200' },
  FAILED: { label: 'Lỗi xử lý', cls: 'bg-red-50 text-red-700 border-red-200' },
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

function fmtDate(iso: string | null | undefined): string {
  if (!iso) return 'Không giới hạn'
  const [y, m, d] = iso.split('-')
  return y && m && d ? `${d}/${m}/${y}` : iso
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

  return (
    <div className="space-y-4">
      {/* KPI Summary Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
        <div className="rounded-xl border border-line bg-surface-elevated p-4 shadow-2xs">
          <div className="flex items-center justify-between text-xs text-muted">
            <span>Tổng phiên bản KB</span>
            <BookOpen className="w-4 h-4 text-brand" />
          </div>
          <div className="mt-1.5 text-2xl font-semibold text-heading">
            {summary?.total_versions ?? '—'}
          </div>
          <div className="mt-1 text-xs text-muted">
            Thuộc {summary?.total_documents ?? 0} văn bản quy định
          </div>
        </div>

        <div className="rounded-xl border border-line bg-surface-elevated p-4 shadow-2xs">
          <div className="flex items-center justify-between text-xs text-muted">
            <span>Đang áp dụng</span>
            <CheckCircle2 className="w-4 h-4 text-emerald-600" />
          </div>
          <div className="mt-1.5 text-2xl font-semibold text-emerald-700">
            {summary?.by_effective_status['ACTIVE'] ?? 0}
          </div>
          <div className="mt-1 text-xs text-muted">
            Chưa hiệu lực: {summary?.by_effective_status['UPCOMING'] ?? 0} · Hết hạn:{' '}
            {summary?.by_effective_status['EXPIRED'] ?? 0}
          </div>
        </div>

        <div className="rounded-xl border border-line bg-surface-elevated p-4 shadow-2xs">
          <div className="flex items-center justify-between text-xs text-muted">
            <span>Phiên bản cũ (Audit)</span>
            <History className="w-4 h-4 text-slate-500" />
          </div>
          <div className="mt-1.5 text-2xl font-semibold text-heading">
            {summary?.by_effective_status['SUPERSEDED'] ?? 0}
          </div>
          <div className="mt-1 text-xs text-muted">
            Lưu trữ nguyên vẹn để đối chiếu lịch sử
          </div>
        </div>

        <div className="rounded-xl border border-line bg-surface-elevated p-4 shadow-2xs">
          <div className="flex items-center justify-between text-xs text-muted">
            <span>Lượt AI Agent trích dẫn</span>
            <Quote className="w-4 h-4 text-brand" />
          </div>
          <div className="mt-1.5 text-2xl font-semibold text-heading">
            {summary?.total_citations ?? 0}
          </div>
          <div className="mt-1 text-xs text-muted">
            Trên {summary?.cited_versions ?? 0} phiên bản KB
          </div>
        </div>
      </div>

      {/* Filter Bar */}
      <div className="rounded-xl border border-line bg-surface-elevated p-3.5 shadow-2xs flex flex-wrap items-center gap-3">
        <div className="relative flex-1 min-w-[220px]">
          <Search className="w-4 h-4 text-muted absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            value={searchInput}
            onChange={(e) => setSearchInput(e.target.value)}
            placeholder="Tìm theo tên văn bản, phiên bản hoặc danh mục..."
            className="w-full pl-9 pr-3 py-1.5 text-sm rounded-lg border border-line bg-surface text-heading placeholder:text-muted focus:outline-none focus:ring-2 focus:ring-brand/25"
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
          className="px-3 py-1.5 text-sm rounded-lg border border-line bg-surface text-heading focus:outline-none focus:ring-2 focus:ring-brand/25"
        >
          <option value="">Tất cả trạng thái hiệu lực</option>
          <option value="ACTIVE">Đang áp dụng</option>
          <option value="SUPERSEDED">Bản cũ (Audit)</option>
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
          className="px-3 py-1.5 text-sm rounded-lg border border-line bg-surface text-heading focus:outline-none focus:ring-2 focus:ring-brand/25"
        >
          <option value="">Tất cả trạng thái xử lý</option>
          <option value="INDEXED">Đã lập chỉ mục</option>
          <option value="PENDING">Chờ xử lý</option>
          <option value="FAILED">Lỗi xử lý</option>
        </select>

        <label className="inline-flex items-center gap-2 text-sm text-heading cursor-pointer select-none">
          <input
            type="checkbox"
            checked={Boolean(filter.cited_only)}
            onChange={(e) =>
              setFilter((prev) => ({ ...prev, cited_only: e.target.checked, offset: 0 }))
            }
            className="rounded border-line text-brand focus:ring-brand"
          />
          <span>Chỉ bản đã được Agent trích dẫn</span>
        </label>

        {(filter.q || filter.effective_status || filter.processing_status || filter.cited_only) && (
          <button
            type="button"
            onClick={() => {
              setSearchInput('')
              setFilter({ sort: 'desc', offset: 0, limit: 50 })
            }}
            className="text-xs text-muted hover:text-heading underline cursor-pointer"
          >
            Xóa bộ lọc
          </button>
        )}
      </div>

      {/* Table */}
      <div className="rounded-xl border border-line bg-surface-elevated shadow-2xs overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-sm text-left">
            <thead className="bg-surface border-b border-line text-xs uppercase tracking-wider text-muted">
              <tr>
                <th className="px-4 py-3 font-medium">Văn bản / Danh mục</th>
                <th className="px-3 py-3 font-medium text-center">Phiên bản</th>
                <th className="px-3 py-3 font-medium">Hiệu lực</th>
                <th className="px-3 py-3 font-medium">Trạng thái</th>
                <th className="px-3 py-3 font-medium text-center">Agent trích dẫn</th>
                <th className="px-4 py-3 font-medium text-right">Cập nhật</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-line">
              {loading && !data ? (
                <tr>
                  <td colSpan={6} className="px-4 py-10 text-center text-muted">
                    Đang tải lịch sử phiên bản Kho tri thức...
                  </td>
                </tr>
              ) : !data || data.items.length === 0 ? (
                <tr>
                  <td colSpan={6} className="px-4 py-10 text-center text-muted">
                    Không có phiên bản Kho tri thức nào khớp bộ lọc.
                  </td>
                </tr>
              ) : (
                data.items.map((item: KbAuditVersionItem) => {
                  const eff = EFFECTIVE_BADGE[item.effective_status]
                  const proc = PROCESSING_BADGE[item.processing_status] ?? {
                    label: item.processing_status,
                    cls: 'bg-slate-100 text-slate-600 border-slate-200',
                  }
                  return (
                    <tr
                      key={item.version_id}
                      onClick={() => setSelectedId(item.version_id)}
                      className="hover:bg-surface/70 cursor-pointer transition"
                    >
                      <td className="px-4 py-3">
                        <div className="font-medium text-heading line-clamp-1">{item.title}</div>
                        <div className="text-xs text-muted mt-0.5 flex items-center gap-2">
                          <span>{item.category_title}</span>
                          <span>·</span>
                          <span className="font-mono text-[11px]">
                            SHA {item.content_hash.slice(0, 8)}
                          </span>
                        </div>
                      </td>
                      <td className="px-3 py-3 text-center">
                        <span className="inline-flex items-center px-2 py-0.5 rounded-full text-xs font-semibold bg-surface border border-line text-heading">
                          v{item.version_number}
                          <span className="text-muted font-normal ml-0.5">
                            /{item.latest_version_number}
                          </span>
                        </span>
                      </td>
                      <td className="px-3 py-3 text-xs text-muted whitespace-nowrap">
                        <div>Từ: {fmtDate(item.effective_date)}</div>
                        <div>Đến: {fmtDate(item.expiry_date)}</div>
                      </td>
                      <td className="px-3 py-3">
                        <div className="flex flex-col gap-1 items-start">
                          <span
                            className={`inline-flex items-center px-2 py-0.5 rounded-full text-[11px] font-medium border ${eff.cls}`}
                          >
                            {eff.label}
                          </span>
                          <span
                            className={`inline-flex items-center px-2 py-0.5 rounded-full text-[10px] font-medium border ${proc.cls}`}
                          >
                            {proc.label}
                          </span>
                        </div>
                      </td>
                      <td className="px-3 py-3 text-center">
                        <div className="font-semibold text-heading">{item.citation_count}</div>
                        {item.last_cited_at && (
                          <div className="text-[11px] text-muted">
                            {fmtDateTime(item.last_cited_at)}
                          </div>
                        )}
                      </td>
                      <td className="px-4 py-3 text-right text-xs text-muted whitespace-nowrap">
                        <div>{fmtDateTime(item.updated_at)}</div>
                        <div className="text-[11px] text-heading/80 mt-0.5">
                          {item.updated_by?.username ?? 'Hệ thống / Seed'}
                        </div>
                      </td>
                    </tr>
                  )
                })
              )}
            </tbody>
          </table>
        </div>

        {/* Pagination */}
        {total > 0 && (
          <div className="px-4 py-3 border-t border-line flex items-center justify-between text-xs text-muted">
            <span>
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
              <span>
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
                className="p-1.5 rounded-lg text-muted hover:text-heading hover:bg-surface cursor-pointer"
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
                  <div className="rounded-xl border border-line bg-surface p-4 space-y-2.5 text-sm">
                    <div className="font-semibold text-heading text-base">{detail.title}</div>
                    <div className="flex flex-wrap items-center gap-2">
                      <span
                        className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium border ${EFFECTIVE_BADGE[detail.effective_status].cls}`}
                      >
                        {EFFECTIVE_BADGE[detail.effective_status].label}
                      </span>
                      <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium border border-line bg-surface-elevated text-heading">
                        Phiên bản v{detail.version_number} / v{detail.latest_version_number}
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
