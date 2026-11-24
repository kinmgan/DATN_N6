import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import { FileText, Search } from 'lucide-react'
import type {
  DocumentScope,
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
  { value: 'workspace', label: 'Hồ sơ vay DMS' },
  { value: 'knowledge', label: 'Quy định nội bộ' },
]

const DEBOUNCE_MS = 300

function scopeLabel(scope: DocumentScope): string {
  return scope === 'WORKSPACE' ? 'Hồ sơ vay' : 'Quy định'
}

function ScopeBadge({ scope }: { scope: DocumentScope }) {
  const cls =
    scope === 'WORKSPACE'
      ? 'bg-blue-50 text-blue-700 border-blue-200'
      : 'bg-emerald-50 text-emerald-700 border-emerald-200'
  return (
    <span className={`shrink-0 rounded-full border px-2 py-0.5 text-[10px] font-medium ${cls}`}>
      {scopeLabel(scope)}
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
      <mark key={i} className="rounded-xs bg-amber-200 px-0.5 font-semibold text-heading">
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
  return (
    <button
      type="button"
      disabled={disabled}
      onClick={() => onOpen(doc)}
      title={disabled ? 'Tài liệu chưa có nội dung để xem' : undefined}
      className="flex w-full items-start gap-2 rounded-md border border-line bg-surface-elevated px-3 py-2 text-left hover:border-brand disabled:cursor-not-allowed disabled:opacity-60"
    >
      <FileText className="mt-0.5 h-4 w-4 shrink-0 text-muted" />
      <span className="min-w-0 flex-1">
        <span className="block truncate text-sm font-medium text-heading">{doc.doc_title}</span>
        <span className="block truncate text-[11px] text-muted">
          {[doc.document_type, doc.page_count ? `${doc.page_count} trang` : null, doc.status]
            .filter(Boolean)
            .join(' · ')}
        </span>
      </span>
      <ScopeBadge scope={doc.source_scope} />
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
  const showCatalog = (
    list: WorkspaceDocumentItemOut[],
    title: string,
    groupScope: Exclude<ScopeFilter, 'all'>,
  ) => {
    if (scope !== 'all' && scope !== groupScope) return null
    const filtered = docId ? list.filter((d) => d.doc_id === docId) : list
    return (
      <section>
        <h4 className="mb-1 text-xs font-semibold uppercase tracking-wide text-muted">
          {title} ({filtered.length})
        </h4>
        {filtered.length === 0 ? (
          <p className="rounded-md border border-dashed border-line px-3 py-2 text-xs text-muted">
            Không có tài liệu.
          </p>
        ) : (
          <div className="space-y-1.5">
            {filtered.map((d) => (
              <DocumentRow key={`${d.source_scope}-${d.doc_id}`} doc={d} onOpen={openCatalogDoc} />
            ))}
          </div>
        )}
      </section>
    )
  }

  return (
    <div className="flex h-full min-h-0 flex-col">
      <div className="space-y-2 border-b border-line bg-surface-elevated p-3">
        <div className="relative">
          <Search className="pointer-events-none absolute left-2.5 top-2.5 h-4 w-4 text-muted" />
          <input
            type="search"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Enter') void runSearch(input)
            }}
            placeholder="Tìm từ khóa, số liệu trong tài liệu…"
            aria-label="Tìm kiếm tài liệu"
            className="w-full rounded-md border border-line bg-surface py-2 pl-8 pr-3 text-sm text-body outline-none focus:border-brand"
          />
        </div>
        <div className="flex flex-wrap gap-1.5" role="group" aria-label="Phạm vi tìm kiếm">
          {SCOPE_PILLS.map((p) => (
            <button
              key={p.value}
              type="button"
              aria-pressed={scope === p.value}
              onClick={() => changeScope(p.value)}
              className={`rounded-full border px-3 py-1 text-xs ${
                scope === p.value
                  ? 'border-brand bg-brand text-white'
                  : 'border-line bg-surface text-body hover:bg-surface-elevated'
              }`}
            >
              {scope === p.value && p.value === 'all' ? '● ' : ''}
              {p.label}
            </button>
          ))}
        </div>
        <select
          value={docId}
          onChange={(e) => setDocId(e.target.value)}
          aria-label="Lọc theo tài liệu"
          className="w-full rounded-md border border-line bg-surface px-2 py-1.5 text-xs text-body"
        >
          <option value="">Tất cả tài liệu</option>
          {docOptions.map((d) => (
            <option key={`${d.source_scope}-${d.doc_id}`} value={d.doc_id}>
              [{scopeLabel(d.source_scope)}] {d.doc_title}
            </option>
          ))}
        </select>
      </div>

      <div className="min-h-0 flex-1 space-y-3 overflow-auto p-3">
        {!hasQuery && (
          <>
            {catalogLoading && <p className="py-8 text-center text-sm text-muted">Đang tải danh mục…</p>}
            {catalogError && (
              <p role="alert" className="rounded-md border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
                {catalogError}
              </p>
            )}
            {catalog && (
              <>
                {showCatalog(catalog.workspace_documents, 'Tài liệu Hồ sơ vay (DMS)', 'workspace')}
                {showCatalog(
                  catalog.knowledge_documents,
                  'Văn bản Quy định & Chính sách nội bộ',
                  'knowledge',
                )}
              </>
            )}
          </>
        )}

        {hasQuery && (
          <>
            {searching && <p className="py-4 text-center text-sm text-muted">Đang tìm…</p>}
            {searchError && (
              <p role="alert" className="rounded-md border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
                {searchError}
              </p>
            )}
            {response && !searching && (
              <p className="text-xs text-muted">
                {response.total_found} kết quả cho “{response.query}”
              </p>
            )}
            {response && !searching && response.results.length === 0 && (
              <p className="py-8 text-center text-sm text-muted">Không tìm thấy kết quả phù hợp.</p>
            )}
            {response?.results.map((hit) => {
              const page = hit.page_number ?? 1
              return (
                <article
                  key={hit.chunk_id}
                  className="rounded-md border border-line bg-surface-elevated p-3"
                >
                  <div className="mb-1 flex items-center gap-2">
                    <p className="min-w-0 flex-1 truncate text-sm font-semibold text-heading">{hit.doc_title}</p>
                    <ScopeBadge scope={hit.source_scope} />
                    <span className="shrink-0 rounded-full border border-line bg-surface px-2 py-0.5 text-[10px] text-body">
                      Trang {page}
                    </span>
                  </div>
                  <p className="text-xs leading-relaxed text-body">
                    {highlight(snippet(hit.chunk_text, response.query), response.query)}
                  </p>
                  <button
                    type="button"
                    onClick={() => openHit(hit)}
                    className="mt-2 rounded-md border border-brand px-2 py-1 text-xs font-medium text-brand hover:bg-brand hover:text-white"
                  >
                    Mở file gốc trang {page}
                  </button>
                </article>
              )
            })}
          </>
        )}
      </div>
    </div>
  )
}
