/**
 * Trang Quản lý Kho tri thức – Admin
 * URL: /knowledge
 */

import { useCallback, useEffect, useState } from 'react'
import { AlertTriangle, CheckCircle2, ChevronLeft, ChevronRight, Clock, Database, RefreshCw, Upload } from 'lucide-react'
import { CategoryManagerModal } from '@/components/knowledge/CategoryManagerModal'
import { DeleteKnowledgeModal } from '@/components/knowledge/DeleteKnowledgeModal'
import { DocumentDetailModal } from '@/components/knowledge/DocumentDetailModal'
import { EditDocumentModal } from '@/components/knowledge/EditDocumentModal'
import { KnowledgeDocumentTable } from '@/components/knowledge/KnowledgeDocumentTable'
import { KnowledgeFilterBar } from '@/components/knowledge/KnowledgeFilterBar'
import { KnowledgeSearchModal } from '@/components/knowledge/KnowledgeSearchModal'
import { UploadDocumentModal } from '@/components/knowledge/UploadDocumentModal'
import { Button, EmptyState, ErrorAlert, Spinner } from '@/components/ui/primitives'
import type {
  KnowledgeCategoryOut,
  KnowledgeDocumentListItemOut,
  ListDocumentsParams,
} from '@/services/knowledgeService'
import { knowledgeService, PROCESSING_STATUSES } from '@/services/knowledgeService'

/** Chu kỳ tự làm mới khi còn tài liệu đang được worker xử lý. */
const POLL_INTERVAL_MS = 5000

type DialogState =
  | { type: 'categories' }
  | { type: 'upload' }
  | { type: 'search' }
  | { type: 'detail'; docId: string }
  | { type: 'edit-category'; doc: KnowledgeDocumentListItemOut }
  | { type: 'delete'; doc: KnowledgeDocumentListItemOut }
  | null

export default function KnowledgeOpsPage() {
  const [categories, setCategories] = useState<KnowledgeCategoryOut[]>([])
  const [documents, setDocuments] = useState<KnowledgeDocumentListItemOut[]>([])
  const [total, setTotal] = useState(0)
  const [summary, setSummary] = useState({ total: 0, indexed: 0, processing: 0, failed: 0 })
  const [loading, setLoading] = useState(false)
  const [fetchError, setFetchError] = useState('')
  const [dialog, setDialog] = useState<DialogState>(null)

  const [filters, setFilters] = useState<ListDocumentsParams>({
    offset: 0,
    limit: 20,
  })

  const fetchCategories = useCallback(async () => {
    try {
      const res = await knowledgeService.listCategories(undefined, 0, 200)
      setCategories(res.items)
    } catch {
      // Lỗi tải danh mục sẽ được phản ánh qua fetchError nếu cần
    }
  }, [])

  const fetchDocuments = useCallback(async (params: ListDocumentsParams) => {
    setLoading(true)
    setFetchError('')
    try {
      const res = await knowledgeService.listDocuments(params)
      setDocuments(res.items)
      setTotal(res.total)
    } catch {
      setFetchError('Không thể tải danh sách tài liệu kho tri thức. Vui lòng thử lại.')
    } finally {
      setLoading(false)
    }
  }, [])

  const fetchSummary = useCallback(async () => {
    try {
      const [allRes, indexedRes, pendingRes, extractedRes, failedRes] = await Promise.all([
        knowledgeService.listDocuments({ limit: 1 }),
        knowledgeService.listDocuments({ status: 'INDEXED', limit: 1 }),
        knowledgeService.listDocuments({ status: 'PENDING', limit: 1 }),
        knowledgeService.listDocuments({ status: 'TEXT_EXTRACTED', limit: 1 }),
        knowledgeService.listDocuments({ status: 'FAILED', limit: 1 }),
      ])
      setSummary({
        total: allRes.total,
        indexed: indexedRes.total,
        processing: pendingRes.total + extractedRes.total,
        failed: failedRes.total,
      })
    } catch {
      // Giữ số liệu cũ nếu lỗi mạng tạm thời
    }
  }, [])

  useEffect(() => {
    fetchCategories()
    fetchSummary()
  }, [fetchCategories, fetchSummary])

  useEffect(() => {
    fetchDocuments(filters)
  }, [filters, fetchDocuments])

  // Tự làm mới (im lặng, không bật spinner) khi còn tài liệu PENDING / TEXT_EXTRACTED
  const hasProcessing = documents.some((d) => {
    const status = d.latest_version?.content.status
    return status !== undefined && PROCESSING_STATUSES.includes(status)
  })

  useEffect(() => {
    if (!hasProcessing) return
    const timer = window.setInterval(async () => {
      try {
        const res = await knowledgeService.listDocuments(filters)
        setDocuments(res.items)
        setTotal(res.total)
      } catch {
        // Bỏ qua lỗi polling; người dùng vẫn có thể bấm Làm mới thủ công
      }
    }, POLL_INTERVAL_MS)
    return () => window.clearInterval(timer)
  }, [hasProcessing, filters])

  const refreshAll = () => {
    fetchCategories()
    fetchSummary()
    fetchDocuments(filters)
  }

  const closeAndRefresh = () => {
    setDialog(null)
    refreshAll()
  }

  const offset = filters.offset ?? 0
  const limit = filters.limit ?? 20
  const currentPage = Math.floor(offset / limit) + 1
  const totalPages = Math.max(1, Math.ceil(total / limit))

  return (
    <div className="max-w-7xl mx-auto space-y-6">
      {/* Header gọn sạch, không icon đóng hộp hay dòng mô tả rập khuôn */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <h1 className="text-[22px] font-semibold font-heading text-heading tracking-tight">
          Kho tri thức
        </h1>

        <div className="flex items-center gap-2 shrink-0 flex-wrap">
          <Button variant="outline" onClick={refreshAll} disabled={loading} title="Làm mới" className="px-3">
            <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
          </Button>
          <Button variant="outline" onClick={() => setDialog({ type: 'search' })}>
            Thử tìm kiếm
          </Button>
          <Button variant="outline" onClick={() => setDialog({ type: 'categories' })}>
            Danh mục ({categories.length})
          </Button>
          <Button onClick={() => setDialog({ type: 'upload' })}>
            <Upload className="w-4 h-4" /> Tải lên tài liệu
          </Button>
        </div>
      </div>

      {/* Thẻ chỉ số mượn bố cục bản mẫu: Số lớn đặt trước · Nhãn gọn dưới · Icon nét mảnh không đóng hộp */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        {[
          {
            label: 'Tổng tài liệu',
            value: summary.total,
            icon: Database,
            active: !filters.status,
            onClick: () => setFilters({ ...filters, status: '', offset: 0 }),
          },
          {
            label: 'Sẵn sàng tra cứu',
            value: summary.indexed,
            icon: CheckCircle2,
            active: filters.status === 'INDEXED',
            onClick: () =>
              setFilters({
                ...filters,
                status: filters.status === 'INDEXED' ? '' : 'INDEXED',
                offset: 0,
              }),
          },
          {
            label: 'Đang xử lý',
            value: summary.processing,
            icon: Clock,
            active: filters.status === 'PENDING' || filters.status === 'TEXT_EXTRACTED',
            onClick: () =>
              setFilters({
                ...filters,
                status: filters.status === 'PENDING' ? '' : 'PENDING',
                offset: 0,
              }),
          },
          {
            label: 'Lỗi xử lý',
            value: summary.failed,
            icon: AlertTriangle,
            active: filters.status === 'FAILED',
            onClick: () =>
              setFilters({
                ...filters,
                status: filters.status === 'FAILED' ? '' : 'FAILED',
                offset: 0,
              }),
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

      {/* Bộ lọc dạng pill thoáng */}
      <KnowledgeFilterBar filters={filters} categories={categories} onChange={setFilters} />

      {fetchError && <ErrorAlert message={fetchError} />}

      {/* Bảng dữ liệu */}
      {loading && documents.length === 0 ? (
        <div className="flex justify-center py-16">
          <Spinner />
        </div>
      ) : documents.length === 0 ? (
        <div className="bg-surface-elevated border border-line rounded-xl shadow-2xs">
          <EmptyState message="Chưa có tài liệu tri thức nào phù hợp với bộ lọc." />
        </div>
      ) : (
        <KnowledgeDocumentTable
          items={documents}
          onViewDetail={(doc) => setDialog({ type: 'detail', docId: doc.doc_id })}
          onEditCategory={(doc) => setDialog({ type: 'edit-category', doc })}
          onDelete={(doc) => setDialog({ type: 'delete', doc })}
        />
      )}

      {/* Phân trang */}
      {totalPages > 1 && (
        <div className="flex items-center justify-between text-sm text-muted">
          <span>
            {offset + 1}–{Math.min(offset + limit, total)} / {total} tài liệu
          </span>
          <div className="flex items-center gap-1">
            <button
              disabled={offset <= 0}
              onClick={() => setFilters((f) => ({ ...f, offset: Math.max(0, offset - limit) }))}
              className="p-1.5 rounded-md border border-line bg-page text-body hover:bg-surface disabled:opacity-30 disabled:cursor-not-allowed transition-colors cursor-pointer"
            >
              <ChevronLeft className="w-4 h-4" />
            </button>
            <span className="px-3 py-1 rounded-md bg-surface border border-line text-heading text-xs font-medium">
              {currentPage} / {totalPages}
            </span>
            <button
              disabled={offset + limit >= total}
              onClick={() => setFilters((f) => ({ ...f, offset: offset + limit }))}
              className="p-1.5 rounded-md border border-line bg-page text-body hover:bg-surface disabled:opacity-30 disabled:cursor-not-allowed transition-colors cursor-pointer"
            >
              <ChevronRight className="w-4 h-4" />
            </button>
          </div>
        </div>
      )}

      {/* Modals */}
      {dialog?.type === 'categories' && (
        <CategoryManagerModal
          categories={categories}
          onClose={() => setDialog(null)}
          onChanged={refreshAll}
        />
      )}
      {dialog?.type === 'upload' && (
        <UploadDocumentModal
          categories={categories}
          onClose={() => setDialog(null)}
          onCreated={closeAndRefresh}
        />
      )}
      {dialog?.type === 'search' && (
        <KnowledgeSearchModal
          categories={categories}
          onClose={() => setDialog(null)}
          onOpenDocument={(docId) => setDialog({ type: 'detail', docId })}
        />
      )}
      {dialog?.type === 'detail' && (
        <DocumentDetailModal
          docId={dialog.docId}
          onClose={() => setDialog(null)}
          onChanged={refreshAll}
        />
      )}
      {dialog?.type === 'edit-category' && (
        <EditDocumentModal
          document={dialog.doc}
          categories={categories}
          onClose={() => setDialog(null)}
          onUpdated={closeAndRefresh}
        />
      )}
      {dialog?.type === 'delete' && (
        <DeleteKnowledgeModal
          document={dialog.doc}
          onClose={() => setDialog(null)}
          onDeleted={closeAndRefresh}
        />
      )}
    </div>
  )
}
