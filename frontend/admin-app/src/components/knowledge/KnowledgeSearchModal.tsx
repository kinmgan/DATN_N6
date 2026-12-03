import { useState } from 'react'
import type { FormEvent } from 'react'
import { FileText, Search } from 'lucide-react'
import type { KnowledgeCategoryOut, KnowledgeSearchHitOut } from '@/services/knowledgeService'
import { getApiErrorMessage, knowledgeService } from '@/services/knowledgeService'
import { Button, EmptyState, ErrorAlert, Input, Modal, Select } from '@/components/ui/primitives'

interface Props {
  categories: KnowledgeCategoryOut[]
  onClose: () => void
  onOpenDocument: (docId: string) => void
}

/** Kiểm tra nhanh chất lượng lập chỉ mục: gọi GET /knowledge/search và hiển thị các đoạn truy hồi. */
export function KnowledgeSearchModal({ categories, onClose, onOpenDocument }: Props) {
  const [query, setQuery] = useState('')
  const [categoryId, setCategoryId] = useState('')
  const [activeOnly, setActiveOnly] = useState(true)
  const [hits, setHits] = useState<KnowledgeSearchHitOut[] | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  const handleSearch = async (e: FormEvent) => {
    e.preventDefault()
    const q = query.trim()
    if (!q) return
    setError('')
    setLoading(true)
    try {
      const res = await knowledgeService.search({
        q,
        category_id: categoryId || undefined,
        active_only: activeOnly,
        top_k: 8,
      })
      setHits(res.items)
    } catch (err) {
      setError(getApiErrorMessage(err, 'Không thể tìm kiếm trong kho tri thức.'))
    } finally {
      setLoading(false)
    }
  }

  return (
    <Modal title="Kiểm tra tra cứu tài liệu" onClose={onClose}>
      <form onSubmit={handleSearch} className="space-y-3">
        <Input
          label="Câu hỏi / nội dung cần tìm"
          placeholder="Ví dụ: lãi suất cho vay tối đa đối với doanh nghiệp"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          autoFocus
        />
        <Select label="Danh mục" value={categoryId} onChange={(e) => setCategoryId(e.target.value)}>
          <option value="">Tất cả danh mục</option>
          {categories.map((cat) => (
            <option key={cat.knowledge_category_id} value={cat.knowledge_category_id}>
              {cat.title}
            </option>
          ))}
        </Select>
        <label className="flex items-center gap-2 text-sm text-body cursor-pointer">
          <input type="checkbox" checked={activeOnly} onChange={(e) => setActiveOnly(e.target.checked)} />
          Chỉ phiên bản mới nhất đang hiệu lực
        </label>
        <div className="flex justify-end">
          <Button type="submit" loading={loading} disabled={!query.trim()}>
            <Search className="w-4 h-4" /> Tìm kiếm
          </Button>
        </div>
      </form>

      <div className="mt-4 space-y-3">
        {error && <ErrorAlert message={error} />}
        {hits !== null && hits.length === 0 && !error && (
          <EmptyState message="Không tìm thấy đoạn văn bản phù hợp (hoặc tài liệu chưa hoàn tất xử lý)." />
        )}
        {hits && hits.length > 0 && (
          <ul className="max-h-80 overflow-y-auto space-y-2 pr-1">
            {hits.map((hit) => (
              <li key={hit.chunk_id} className="p-3 rounded-lg border border-line bg-surface space-y-1.5">
                <div className="flex items-start justify-between gap-2">
                  <button
                    type="button"
                    disabled={!hit.doc_id}
                    onClick={() => hit.doc_id && onOpenDocument(hit.doc_id)}
                    className="flex items-center gap-1.5 text-sm font-medium text-heading hover:text-brand text-left cursor-pointer disabled:cursor-default"
                  >
                    <FileText className="w-4 h-4 shrink-0" />
                    {hit.document_title ?? 'Tài liệu không thuộc kho tri thức'}
                  </button>
                  <span className="text-xs text-muted whitespace-nowrap">
                    {hit.page_number != null && `Trang ${hit.page_number} · `}
                    Độ phù hợp {Math.max(0, Math.round((1 - hit.distance) * 100))}%
                  </span>
                </div>
                <p className="text-xs text-body whitespace-pre-line line-clamp-4">{hit.chunk_text}</p>
              </li>
            ))}
          </ul>
        )}
      </div>
    </Modal>
  )
}
