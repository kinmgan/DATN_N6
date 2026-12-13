import { Search } from 'lucide-react'
import type { DocumentProcessingStatus } from '@shared/index'
import type { KnowledgeCategoryOut, ListDocumentsParams } from '@/services/knowledgeService'
import { Select } from '@/components/ui/primitives'

interface Props {
  filters: ListDocumentsParams
  categories: KnowledgeCategoryOut[]
  onChange: (next: ListDocumentsParams) => void
}

export function KnowledgeFilterBar({ filters, categories, onChange }: Props) {
  return (
    <div className="flex flex-col md:flex-row items-stretch md:items-center gap-3">
      <div className="relative flex-1 max-w-md">
        <input
          type="text"
          placeholder="Tìm kiếm văn bản, quy chế..."
          value={filters.search ?? ''}
          onChange={(e) => onChange({ ...filters, search: e.target.value, offset: 0 })}
          className="w-full pl-4 pr-10 py-2 rounded-full bg-surface-elevated border border-[#cfdcd7] text-sm text-heading placeholder:text-muted/80 shadow-2xs focus:outline-none focus:ring-2 focus:ring-brand/15 focus:border-brand transition"
        />
        <Search className="w-4 h-4 text-muted absolute right-3.5 top-1/2 -translate-y-1/2 pointer-events-none" />
      </div>

      <div className="w-full md:w-56">
        <Select
          value={filters.category_id ?? ''}
          onChange={(e) => onChange({ ...filters, category_id: e.target.value || undefined, offset: 0 })}
          className="rounded-full px-4 border-[#cfdcd7] shadow-2xs"
        >
          <option value="">Tất cả danh mục</option>
          {categories.map((cat) => (
            <option key={cat.knowledge_category_id} value={cat.knowledge_category_id}>
              {cat.title}
            </option>
          ))}
        </Select>
      </div>

      <div className="w-full md:w-48">
        <Select
          value={filters.status ?? ''}
          onChange={(e) =>
            onChange({
              ...filters,
              status: (e.target.value as DocumentProcessingStatus | '') || '',
              offset: 0,
            })
          }
          className="rounded-full px-4 border-[#cfdcd7] shadow-2xs"
        >
          <option value="">Tất cả trạng thái</option>
          <option value="INDEXED">Sẵn sàng tra cứu</option>
          <option value="PENDING">Đang chờ xử lý</option>
          <option value="TEXT_EXTRACTED">Đang xử lý</option>
          <option value="FAILED">Lỗi xử lý</option>
        </Select>
      </div>

      <label className="inline-flex items-center gap-2 text-sm text-body cursor-pointer select-none">
        <input
          type="checkbox"
          checked={filters.active_only ?? false}
          onChange={(e) => onChange({ ...filters, active_only: e.target.checked || undefined, offset: 0 })}
          className="w-4 h-4 accent-brand cursor-pointer"
        />
        Đang hiệu lực
      </label>
    </div>
  )
}
