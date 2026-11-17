import { Search } from 'lucide-react'
import type { DocumentProcessingStatus } from '@shared/index'
import type { KnowledgeCategoryOut, ListDocumentsParams } from '@/services/knowledgeService'
import { Input, Select } from '@/components/ui/primitives'

interface Props {
  filters: ListDocumentsParams
  categories: KnowledgeCategoryOut[]
  onChange: (next: ListDocumentsParams) => void
}

export function KnowledgeFilterBar({ filters, categories, onChange }: Props) {
  return (
    <div className="bg-surface border border-line rounded-xl p-4 grid grid-cols-1 md:grid-cols-4 gap-3 items-end">
      <div className="md:col-span-2 relative">
        <label className="block text-xs font-medium text-muted mb-1">Tìm kiếm tài liệu</label>
        <div className="relative">
          <Search className="w-4 h-4 text-muted absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none" />
          <Input
            placeholder="Nhập tiêu đề văn bản, quy chế..."
            value={filters.search ?? ''}
            onChange={(e) => onChange({ ...filters, search: e.target.value, offset: 0 })}
            className="pl-9"
          />
        </div>
      </div>

      <Select
        label="Danh mục"
        value={filters.category_id ?? ''}
        onChange={(e) => onChange({ ...filters, category_id: e.target.value || undefined, offset: 0 })}
      >
        <option value="">Tất cả danh mục</option>
        {categories.map((cat) => (
          <option key={cat.knowledge_category_id} value={cat.knowledge_category_id}>
            {cat.title}
          </option>
        ))}
      </Select>

      <Select
        label="Trạng thái xử lý"
        value={filters.status ?? ''}
        onChange={(e) =>
          onChange({
            ...filters,
            status: (e.target.value as DocumentProcessingStatus | '') || '',
            offset: 0,
          })
        }
      >
        <option value="">Tất cả trạng thái</option>
        <option value="INDEXED">Đã lập chỉ mục (INDEXED)</option>
        <option value="PENDING">Đang chờ (PENDING)</option>
        <option value="TEXT_EXTRACTED">Đã trích xuất (TEXT_EXTRACTED)</option>
        <option value="FAILED">Lỗi xử lý (FAILED)</option>
      </Select>
    </div>
  )
}
