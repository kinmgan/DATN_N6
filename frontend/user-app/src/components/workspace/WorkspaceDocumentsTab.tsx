import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import {
  AlertCircle,
  AlertTriangle,
  ArrowUpRight,
  BookOpen,
  ChevronRight,
  FileText,
  Loader2,
  Search,
  X,
} from 'lucide-react'
import type {
  DocumentScope,
  OcrSummaryOut,
  WorkspaceDocumentItemOut,
  WorkspaceDocumentListResponse,
  WorkspaceDocumentSearchHitOut,
  WorkspaceDocumentSearchResponse,
} from '@shared/index'
import { getErrorMessage } from '@/lib/api-client'
import { workspaceService } from '@/services/workspace.service'

export interface InspectDocumentPayload {
  contentId: string
  docTitle: string
  documentType?: string | null
  sourceScope: DocumentScope
  pageNumber: number
  chunkId?: string | null
  boundingBoxes?: Array<Record<string, unknown>> | null
  quoteSnippet?: string | null
}

export interface WorkspaceDocumentsTabProps {
  workspaceId: string
  onInspectDocument: (payload: InspectDocumentPayload) => void
}

type ScopeFilter = 'all' | 'workspace' | 'knowledge'

const SCOPE_PILLS: Array<{ value: ScopeFilter; label: string }> = [
  { value: 'all', label: 'Tất cả' },
  { value: 'workspace', label: 'Hồ sơ vay' },
  { value: 'knowledge', label: 'Quy định nội bộ' },
]

const DEBOUNCE_MS = 300

function scopeLabel(scope: DocumentScope): string {
  return scope === 'WORKSPACE' ? 'Hồ sơ vay' : 'Quy định'
}

function formatDocumentType(docType?: string | null): string | null {
  if (!docType) return null
  const trimmed = docType.trim()
  if (!trimmed) return null
  return trimmed.charAt(0).toUpperCase() + trimmed.slice(1)
}

function ScopeBadge({ scope }: { scope: DocumentScope }) {
  const cls =
    scope === 'WORKSPACE'
      ? 'bg-blue-50/90 text-blue-700 border-blue-200/80'
      : 'bg-emerald-50/90 text-emerald-700 border-emerald-200/80'
  return (
    <span className={`shrink-0 rounded-full border px-2 py-0.5 text-[10px] font-medium ${cls}`}>
      {scopeLabel(scope)}
    </span>
  )
}

const MAX_PAGES_IN_TOOLTIP = 20

function formatPages(pages: number[]): string {
  const shown = pages.slice(0, MAX_PAGES_IN_TOOLTIP).join(', ')
  return pages.length > MAX_PAGES_IN_TOOLTIP ? `${shown}, …` : shown
}

/** Nhãn của tài liệu đã lập chỉ mục. Không có `summary` thì không hiện điểm và không cảnh báo. */
function QualityBadge({ summary }: { summary?: OcrSummaryOut | null }) {
  const reviewPages = summary?.review_pages ?? []
  const rotatedPages = summary?.rotated_pages ?? []
  const needsReview = reviewPages.length > 0
  const confidence =
    summary?.confidence != null ? `${Math.round(summary.confidence * 100)}%` : null
  const tooltip = [
    needsReview ? `Trang cần kiểm tra: ${formatPages(reviewPages)}` : null,
    rotatedPages.length > 0 ? `Trang đã tự xoay: ${formatPages(rotatedPages)}` : null,
    confidence
      ? `Độ tin cậy ${confidence} do mô hình OCR tự đánh giá, không bảo đảm nội dung đúng.`
      : null,
  ]
    .filter(Boolean)
    .join('\n')

  return (
    <span
      title={tooltip || 'Tài liệu đã sẵn sàng để tra cứu'}
      className={`inline-flex shrink-0 items-center gap-1 rounded-full border px-2 py-0.5 text-[11px] font-medium ${
        needsReview
          ? 'border-amber-200/80 bg-amber-50 text-amber-700'
          : 'border-emerald-200/80 bg-emerald-50 text-emerald-700'
      }`}
    >
      {needsReview && <AlertTriangle className="h-3 w-3 shrink-0" />}
      {needsReview ? `Cần kiểm tra (${reviewPages.length} trang)` : 'Sẵn sàng'}
      {confidence && <span className="opacity-75">· {confidence}</span>}
    </span>
  )
}

function StatusBadge({ doc }: { doc: WorkspaceDocumentItemOut }) {
  const { status } = doc
  if (!status) return null
  if (status === 'INDEXED') return <QualityBadge summary={doc.ocr_summary} />

  if (status === 'FAILED') {
    return (
      <span
        title="Hệ thống chưa bóc tách được nội dung tài liệu này"
        className="inline-flex shrink-0 items-center gap-1 rounded-full border border-red-200/80 bg-red-50 px-2 py-0.5 text-[11px] font-medium text-red-700"
      >
        <AlertCircle className="h-3 w-3 shrink-0" />
        Lỗi đọc file
      </span>
    )
  }

  if (status === 'TEXT_EXTRACTED') {
    return (
      <span
        title="Tài liệu đang được chuẩn bị để tra cứu"
        className="inline-flex shrink-0 items-center gap-1 rounded-full border border-blue-200/80 bg-blue-50 px-2 py-0.5 text-[11px] font-medium text-blue-700"
      >
        <Loader2 className="h-3 w-3 shrink-0 animate-spin" />
        Đang xử lý
      </span>
    )
  }

  return (
    <span
      title="Tài liệu đang chờ hệ thống xử lý"
      className="inline-flex shrink-0 items-center gap-1 rounded-full border border-amber-200/80 bg-amber-50 px-2 py-0.5 text-[11px] font-medium text-amber-700"
    >
      Chờ xử lý
    </span>
  )
}

function escapeRegExp(s: string): string {
  return s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')
}

function highlight(textValue: string, query: string): ReactNode {
  const terms = query
    .split(/\s+/)
    .map((t) => t.trim())
    .filter((t) => t.length >= 2)
  if (terms.length === 0) return textValue
  const re = new RegExp(`(${terms.map(escapeRegExp).join('|')})`, 'gi')
  const lower = terms.map((t) => t.toLowerCase())
  return textValue.split(re).map((part, i) =>
    lower.includes(part.toLowerCase()) ? (
      <mark key={i} className="rounded-xs bg-amber-200/90 px-0.5 font-semibold text-heading">
        {part}
      </mark>
    ) : (
      <span key={i}>{part}</span>
    ),
  )
}

function snippet(chunkText: string, query: string, max = 280): string {
  if (chunkText.length <= max) return chunkText
  const firstTerm = query
    .split(/\s+/)
    .find((t) => t.length >= 2 && chunkText.toLowerCase().includes(t.toLowerCase()))
  const idx = firstTerm ? chunkText.toLowerCase().indexOf(firstTerm.toLowerCase()) : 0
  const start = Math.max(0, idx - 80)
  const end = Math.min(chunkText.length, start + max)
  return `${start > 0 ? '…' : ''}${chunkText.slice(start, end)}${end < chunkText.length ? '…' : ''}`
}

function DocumentRow({
  doc,
  onOpen,
}: {
  doc: WorkspaceDocumentItemOut
  onOpen: (doc: WorkspaceDocumentItemOut) => void
}) {
  const disabled = !doc.content_id
  const isWorkspace = doc.source_scope === 'WORKSPACE'
  const metaText = [
    formatDocumentType(doc.document_type),
    doc.page_count ? `${doc.page_count} trang` : null,
  ]
    .filter(Boolean)
    .join(' · ')
  const showChevron = !disabled && (!doc.status || doc.status === 'INDEXED')

  return (
    <button
      type="button"
      disabled={disabled}
      onClick={() => onOpen(doc)}
      title={disabled ? 'Tài liệu chưa có nội dung để xem' : doc.doc_title}
      className="group flex w-full items-center gap-3 px-3 py-2.5 text-left transition-colors hover:bg-surface/80 disabled:cursor-not-allowed disabled:opacity-55 cursor-pointer"
    >
      <span
        className={`flex h-8 w-8 shrink-0 items-center justify-center rounded-lg ${
          isWorkspace
            ? 'bg-blue-50/90 text-blue-600'
            : 'bg-emerald-50/90 text-emerald-600'
        }`}
      >
        {isWorkspace ? (
          <FileText className="h-4 w-4" />
        ) : (
          <BookOpen className="h-4 w-4" />
        )}
      </span>

      <span className="min-w-0 flex-1">
        <span className="block truncate text-[13px] font-medium leading-snug text-heading">
          {doc.doc_title}
        </span>
        {metaText && (
          <span className="mt-0.5 block truncate text-xs text-muted">{metaText}</span>
        )}
      </span>

      <StatusBadge doc={doc} />
      {showChevron && (
        <ChevronRight className="h-4 w-4 shrink-0 text-muted/40 transition-all group-hover:translate-x-0.5 group-hover:text-body" />
      )}
    </button>
  )
}

export function WorkspaceDocumentsTab({ workspaceId, onInspectDocument }: WorkspaceDocumentsTabProps) {
  const [catalog, setCatalog] = useState<WorkspaceDocumentListResponse | null>(null)
  const [catalogError, setCatalogError] = useState<string | null>(null)
  const [catalogLoading, setCatalogLoading] = useState(true)

  const [input, setInput] = useState('')
  const [scope, setScope] = useState<ScopeFilter>('all')
  const [docId, setDocId] = useState('')
  const [response, setResponse] = useState<WorkspaceDocumentSearchResponse | null>(null)
  const [searching, setSearching] = useState(false)
  const [searchError, setSearchError] = useState<string | null>(null)
  const requestSeq = useRef(0)

  useEffect(() => {
    let cancelled = false
    workspaceService
      .listDocuments(workspaceId)
      .then((data) => {
        if (!cancelled) setCatalog(data)
      })
      .catch((err: unknown) => {
        if (!cancelled) setCatalogError(getErrorMessage(err, 'Không tải được danh mục tài liệu'))
      })
      .finally(() => {
        if (!cancelled) setCatalogLoading(false)
      })
    return () => {
      cancelled = true
    }
  }, [workspaceId])

  const allDocs = useMemo(
    () => [...(catalog?.workspace_documents ?? []), ...(catalog?.knowledge_documents ?? [])],
    [catalog],
  )
  const reviewPagesByContentId = useMemo(() => {
    const map = new Map<string, Set<number>>()
    for (const doc of allDocs) {
      if (doc.content_id && doc.ocr_summary?.review_pages?.length) {
        map.set(doc.content_id, new Set(doc.ocr_summary.review_pages))
      }
    }
    return map
  }, [allDocs])
  const docOptions = useMemo(
    () =>
      allDocs.filter((d) => {
        if (scope === 'workspace') return d.source_scope === 'WORKSPACE'
        if (scope === 'knowledge') return d.source_scope === 'KNOWLEDGE'
        return true
      }),
    [allDocs, scope],
  )

  const runSearch = useCallback(
    async (q: string) => {
      const query = q.trim()
      const seq = ++requestSeq.current
      if (!query) {
        setResponse(null)
        setSearchError(null)
        setSearching(false)
        return
      }
      setSearching(true)
      setSearchError(null)
      try {
        const data = await workspaceService.searchDocuments(workspaceId, {
          q: query,
          scope,
          doc_id: docId || undefined,
        })
        if (seq === requestSeq.current) setResponse(data)
      } catch (err: unknown) {
        if (seq === requestSeq.current) setSearchError(getErrorMessage(err, 'Tìm kiếm thất bại'))
      } finally {
        if (seq === requestSeq.current) setSearching(false)
      }
    },
    [workspaceId, scope, docId],
  )

  // Debounce 300ms khi đổi từ khóa / phạm vi / tài liệu
  useEffect(() => {
    const timer = setTimeout(() => void runSearch(input), DEBOUNCE_MS)
    return () => clearTimeout(timer)
  }, [input, runSearch])

  const changeScope = (next: ScopeFilter) => {
    setScope(next)
    // Bỏ lọc tài liệu nếu tài liệu đang chọn không thuộc phạm vi mới
    const picked = allDocs.find((d) => d.doc_id === docId)
    if (
      picked &&
      ((next === 'workspace' && picked.source_scope !== 'WORKSPACE') ||
        (next === 'knowledge' && picked.source_scope !== 'KNOWLEDGE'))
    ) {
      setDocId('')
    }
  }

  const openCatalogDoc = (doc: WorkspaceDocumentItemOut) => {
    if (!doc.content_id) return
    onInspectDocument({
      contentId: doc.content_id,
      docTitle: doc.doc_title,
      documentType: doc.document_type,
      sourceScope: doc.source_scope,
      pageNumber: 1,
    })
  }

  const openHit = (hit: WorkspaceDocumentSearchHitOut) => {
    onInspectDocument({
      contentId: hit.content_id,
      docTitle: hit.doc_title,
      documentType: hit.document_type,
      sourceScope: hit.source_scope,
      pageNumber: hit.page_number ?? 1,
      chunkId: hit.chunk_id,
      boundingBoxes: hit.bounding_boxes ?? null,
      quoteSnippet: hit.chunk_text,
    })
  }

  const hasQuery = input.trim().length > 0
  const workspaceCount = catalog?.workspace_documents.length ?? 0
  const knowledgeCount = catalog?.knowledge_documents.length ?? 0
  const totalCount = workspaceCount + knowledgeCount

  const scopeCount = (value: ScopeFilter): number | null => {
    if (!catalog) return null
    if (value === 'workspace') return workspaceCount
    if (value === 'knowledge') return knowledgeCount
    return totalCount
  }

  const showCatalog = (
    list: WorkspaceDocumentItemOut[],
    title: string,
    groupScope: Exclude<ScopeFilter, 'all'>,
  ) => {
    if (scope !== 'all' && scope !== groupScope) return null
    const filtered = docId ? list.filter((d) => d.doc_id === docId) : list
    return (
      <section className="py-2 first:pt-1">
        <div className="mb-1 flex items-center justify-between px-3">
          <h4 className="text-[11px] font-semibold uppercase tracking-wider text-muted">
            {title}
          </h4>
          <span className="text-[11px] font-medium text-muted">{filtered.length}</span>
        </div>
        {filtered.length === 0 ? (
          <p className="mx-3 rounded-lg bg-surface/60 px-3 py-4 text-center text-xs text-muted">
            Không có tài liệu.
          </p>
        ) : (
          <div className="divide-y divide-line/60">
            {filtered.map((d) => (
              <DocumentRow key={`${d.source_scope}-${d.doc_id}`} doc={d} onOpen={openCatalogDoc} />
            ))}
          </div>
        )}
      </section>
    )
  }

  return (
    <div className="flex h-full min-h-0 flex-col bg-surface-elevated">
      <div className="space-y-2 border-b border-line/60 px-3 py-2.5">
        <div className="relative">
          <Search className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-muted/80" />
          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Enter') void runSearch(input)
            }}
            placeholder="Tìm từ khóa, số liệu trong tài liệu…"
            aria-label="Tìm kiếm tài liệu"
            className="w-full rounded-lg border border-line/80 bg-surface/60 py-1.5 pl-8 pr-7 text-[13px] text-body placeholder:text-muted/75 outline-none transition-colors focus:border-brand focus:bg-surface-elevated"
          />
          {input && (
            <button
              type="button"
              onClick={() => setInput('')}
              aria-label="Xóa từ khóa tìm kiếm"
              className="absolute right-1.5 top-1/2 -translate-y-1/2 rounded-md p-1 text-muted transition-colors hover:bg-surface hover:text-heading cursor-pointer"
            >
              <X className="h-3.5 w-3.5" />
            </button>
          )}
        </div>

        <div className="flex flex-wrap items-center gap-1.5" role="group" aria-label="Phạm vi tìm kiếm">
          {SCOPE_PILLS.map((p) => {
            const count = scopeCount(p.value)
            const active = scope === p.value
            return (
              <button
                key={p.value}
                type="button"
                aria-pressed={active}
                onClick={() => changeScope(p.value)}
                className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-[11.5px] font-medium transition-colors cursor-pointer ${
                  active
                    ? 'bg-brand text-white'
                    : 'bg-surface/80 text-body hover:bg-surface hover:text-heading'
                }`}
              >
                <span>{p.label}</span>
                {count !== null && (
                  <span className={`text-[10.5px] ${active ? 'text-white/75' : 'text-muted'}`}>
                    {count}
                  </span>
                )}
              </button>
            )
          })}
        </div>

        {(hasQuery || docId) && (
          <select
            value={docId}
            onChange={(e) => setDocId(e.target.value)}
            aria-label="Lọc theo tài liệu"
            className="w-full rounded-lg border border-line/80 bg-surface/70 px-2.5 py-1.5 text-xs text-body outline-none transition-colors focus:border-brand focus:bg-surface-elevated"
          >
            <option value="">Tất cả tài liệu</option>
            {docOptions.map((d) => (
              <option key={`${d.source_scope}-${d.doc_id}`} value={d.doc_id}>
                [{scopeLabel(d.source_scope)}] {d.doc_title}
              </option>
            ))}
          </select>
        )}
      </div>

      <div className="min-h-0 flex-1 overflow-auto">
        {!hasQuery && (
          <div className="py-1.5">
            {catalogLoading && (
              <div className="flex items-center justify-center gap-2 py-12 text-sm text-muted">
                <Loader2 className="h-4 w-4 animate-spin" />
                <span>Đang tải danh mục…</span>
              </div>
            )}
            {catalogError && (
              <p
                role="alert"
                className="m-3 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700"
              >
                {catalogError}
              </p>
            )}
            {catalog && (
              <>
                {showCatalog(catalog.workspace_documents, 'Hồ sơ vay (DMS)', 'workspace')}
                {showCatalog(
                  catalog.knowledge_documents,
                  'Quy định & Chính sách nội bộ',
                  'knowledge',
                )}
              </>
            )}
          </div>
        )}

        {hasQuery && (
          <div className="space-y-2.5 p-3.5">
            {searching && (
              <div className="flex items-center justify-center gap-2 py-8 text-sm text-muted">
                <Loader2 className="h-4 w-4 animate-spin" />
                <span>Đang tìm kiếm…</span>
              </div>
            )}
            {searchError && (
              <p
                role="alert"
                className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700"
              >
                {searchError}
              </p>
            )}
            {response && !searching && (
              <p className="text-xs text-muted">
                {response.total_found} kết quả cho “{response.query}”
              </p>
            )}
            {response && !searching && response.results.length === 0 && (
              <p className="py-10 text-center text-sm text-muted">
                Không tìm thấy kết quả phù hợp.
              </p>
            )}
            {response?.results.map((hit) => {
              const page = hit.page_number ?? 1
              const pageNeedsReview =
                hit.page_number != null &&
                (reviewPagesByContentId.get(hit.content_id)?.has(hit.page_number) ?? false)
              return (
                <article
                  key={hit.chunk_id}
                  className="rounded-xl border border-line/80 bg-surface/40 p-3.5 transition-colors hover:border-line hover:bg-surface/70"
                >
                  <div className="mb-1.5 flex flex-wrap items-center gap-1.5">
                    <p className="min-w-0 flex-1 truncate text-[13px] font-semibold text-heading">
                      {hit.doc_title}
                    </p>
                    <ScopeBadge scope={hit.source_scope} />
                    <span className="shrink-0 text-[11px] font-medium text-muted">
                      Trang {page}
                    </span>
                    {pageNeedsReview && (
                      <span
                        title="Trang này có chỉ số OCR cần kiểm tra lại khi đối chiếu"
                        className="inline-flex shrink-0 items-center gap-1 rounded-full border border-amber-200/80 bg-amber-50 px-2 py-0.5 text-[10px] font-medium text-amber-700"
                      >
                        <AlertTriangle className="h-3 w-3 shrink-0" />
                        Trang cần kiểm tra
                      </span>
                    )}
                  </div>
                  <p className="text-xs leading-relaxed text-body">
                    {highlight(snippet(hit.chunk_text, response.query), response.query)}
                  </p>
                  <button
                    type="button"
                    onClick={() => openHit(hit)}
                    className="mt-2.5 inline-flex items-center gap-1 text-xs font-medium text-brand transition-opacity hover:underline cursor-pointer"
                  >
                    <span>Mở file gốc trang {page}</span>
                    <ArrowUpRight className="h-3.5 w-3.5" />
                  </button>
                </article>
              )
            })}
          </div>
        )}
      </div>
    </div>
  )
}
