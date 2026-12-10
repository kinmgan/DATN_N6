import { Eye, FolderEdit, Trash2 } from 'lucide-react'
import type { DocumentProcessingStatus } from '@shared/index'
import type { KnowledgeDocumentListItemOut } from '@/services/knowledgeService'
import { Badge } from '@/components/ui/primitives'

interface Props {
  items: KnowledgeDocumentListItemOut[]
  onViewDetail: (doc: KnowledgeDocumentListItemOut) => void
  onEditCategory: (doc: KnowledgeDocumentListItemOut) => void
  onDelete: (doc: KnowledgeDocumentListItemOut) => void
}

const STATUS_BADGE: Record<
  DocumentProcessingStatus,
  { label: string; variant: 'emerald' | 'amber' | 'blue' | 'red' }
> = {
  INDEXED: { label: 'Sẵn sàng tra cứu', variant: 'emerald' },
  PENDING: { label: 'Đang chờ xử lý', variant: 'amber' },
  TEXT_EXTRACTED: { label: 'Đang xử lý', variant: 'blue' },
  FAILED: { label: 'Lỗi xử lý', variant: 'red' },
}

function formatFileType(mime: string): string {
  if (mime.includes('pdf')) return 'PDF'
  if (mime.includes('wordprocessingml') || mime.includes('msword')) return 'Word'
  if (mime.includes('spreadsheetml') || mime.includes('excel')) return 'Excel'
  if (mime.startsWith('image/')) return 'Ảnh'
  if (mime.startsWith('text/')) return 'Văn bản'
  return mime
}

function formatDate(d: string | null | undefined): string {
  if (!d) return '—'
  return new Date(d).toLocaleDateString('vi-VN')
}

export function KnowledgeDocumentTable({ items, onViewDetail, onEditCategory, onDelete }: Props) {
  return (
    <div className="editorial-panel overflow-x-auto">
      <table className="editorial-table text-left">
        <thead>
          <tr>
            <th>Tên tài liệu</th>
            <th>Danh mục</th>
            <th>Phiên bản</th>
            <th>Hiệu lực</th>
            <th>Trạng thái</th>
            <th className="text-right">Thao tác</th>
          </tr>
        </thead>
        <tbody>
          {items.map((doc) => {
            const ver = doc.latest_version
            const statusInfo = ver ? STATUS_BADGE[ver.content.status] : null

            return (
              <tr key={doc.doc_id}>
                <td className="max-w-sm">
                  <button
                    type="button"
                    onClick={() => onViewDetail(doc)}
                    className="font-medium text-heading hover:text-brand text-left line-clamp-2 cursor-pointer transition-colors"
                  >
                    {ver?.title ?? '(Chưa có phiên bản)'}
                  </button>
                  {ver && (
                    <div className="text-xs text-muted mt-1 tabular-nums">
                      {formatFileType(ver.content.mime_type)} · {(ver.content.file_size_bytes / 1024).toFixed(1)} KB
                      {ver.content.page_count ? ` · ${ver.content.page_count} trang` : ''}
                    </div>
                  )}
                </td>
                <td className="text-[13px] text-body">
                  {doc.category_title}
                </td>
                <td className="text-body whitespace-nowrap tabular-nums">
                  <span className="font-medium text-heading">{ver ? `v${ver.version_number}` : '—'}</span>
                  {doc.version_count > 1 && (
                    <span className="text-xs text-muted ml-1">({doc.version_count} bản)</span>
                  )}
                </td>
                <td className="text-xs text-body whitespace-nowrap tabular-nums">
                  <div>{formatDate(ver?.effective_date)}</div>
                  {ver?.expiry_date && (
                    <div className="text-muted mt-0.5">đến {formatDate(ver.expiry_date)}</div>
                  )}
                </td>
                <td className="whitespace-nowrap">
                  {statusInfo ? (
                    <Badge variant={statusInfo.variant}>{statusInfo.label}</Badge>
                  ) : (
                    '—'
                  )}
                </td>
                <td className="text-right whitespace-nowrap">
                  <div className="inline-flex items-center gap-1">
                    <button
                      type="button"
                      onClick={() => onViewDetail(doc)}
                      className="p-1.5 rounded-full text-muted hover:text-brand hover:bg-surface cursor-pointer transition-colors"
                      title="Chi tiết & Phiên bản"
                    >
                      <Eye className="w-4 h-4" />
                    </button>
                    <button
                      type="button"
                      onClick={() => onEditCategory(doc)}
                      className="p-1.5 rounded-full text-muted hover:text-heading hover:bg-surface cursor-pointer transition-colors"
                      title="Đổi danh mục"
                    >
                      <FolderEdit className="w-4 h-4" />
                    </button>
                    <button
                      type="button"
                      onClick={() => onDelete(doc)}
                      className="p-1.5 rounded-full text-muted hover:text-rose-600 hover:bg-rose-50 cursor-pointer transition-colors"
                      title="Xóa tài liệu"
                    >
                      <Trash2 className="w-4 h-4" />
                    </button>
                  </div>
                </td>
              </tr>
            )
          })}
        </tbody>
      </table>
    </div>
  )
}
