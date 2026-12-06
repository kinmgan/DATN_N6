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
    <div className="bg-surface border border-line rounded-xl overflow-hidden">
      <div className="overflow-x-auto">
        <table className="w-full text-sm text-left">
          <thead className="bg-page border-b border-line text-xs font-semibold text-muted uppercase tracking-wider">
            <tr>
              <th className="px-4 py-3">Tài liệu</th>
              <th className="px-4 py-3">Danh mục</th>
              <th className="px-4 py-3">Phiên bản</th>
              <th className="px-4 py-3">Hiệu lực</th>
              <th className="px-4 py-3">Trạng thái</th>
              <th className="px-4 py-3 text-right">Thao tác</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-line">
            {items.map((doc) => {
              const ver = doc.latest_version
              const statusInfo = ver ? STATUS_BADGE[ver.content.status] : null

              return (
                <tr key={doc.doc_id} className="hover:bg-page/60 transition-colors">
                  <td className="px-4 py-3.5 max-w-xs">
                    <button
                      type="button"
                      onClick={() => onViewDetail(doc)}
                      className="font-medium text-heading hover:text-brand text-left line-clamp-2 cursor-pointer"
                    >
                      {ver?.title ?? '(Chưa có phiên bản)'}
                    </button>
                    {ver && (
                      <div className="text-xs text-muted mt-0.5">
                        {formatFileType(ver.content.mime_type)} • {(ver.content.file_size_bytes / 1024).toFixed(1)} KB
                      </div>
                    )}
                  </td>
                  <td className="px-4 py-3.5">
                    <Badge variant="zinc">{doc.category_title}</Badge>
                  </td>
                  <td className="px-4 py-3.5 text-body">
                    {ver ? `v${ver.version_number}` : '—'}
                    <span className="text-xs text-muted ml-1">({doc.version_count} bản)</span>
                  </td>
                  <td className="px-4 py-3.5 text-xs text-body whitespace-nowrap">
                    <div>Từ: {formatDate(ver?.effective_date)}</div>
                    <div className="text-muted">Đến: {formatDate(ver?.expiry_date)}</div>
                  </td>
                  <td className="px-4 py-3.5">
                    {statusInfo ? (
                      <Badge variant={statusInfo.variant}>{statusInfo.label}</Badge>
                    ) : (
                      '—'
                    )}
                  </td>
                  <td className="px-4 py-3.5 text-right whitespace-nowrap">
                    <div className="inline-flex items-center gap-1">
                      <button
                        type="button"
                        onClick={() => onViewDetail(doc)}
                        className="p-1.5 rounded-md text-muted hover:text-brand hover:bg-surface cursor-pointer"
                        title="Chi tiết & Phiên bản"
                      >
                        <Eye className="w-4 h-4" />
                      </button>
                      <button
                        type="button"
                        onClick={() => onEditCategory(doc)}
                        className="p-1.5 rounded-md text-muted hover:text-heading hover:bg-surface cursor-pointer"
                        title="Đổi danh mục"
                      >
                        <FolderEdit className="w-4 h-4" />
                      </button>
                      <button
                        type="button"
                        onClick={() => onDelete(doc)}
                        className="p-1.5 rounded-md text-muted hover:text-red-600 hover:bg-red-50 cursor-pointer"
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
    </div>
  )
}
