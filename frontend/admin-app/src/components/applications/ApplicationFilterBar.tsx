import { useState } from 'react'
import { RefreshCw, Search } from 'lucide-react'
import type { ApplicationStatus } from '@shared/index'
import { Button } from '@/components/ui/primitives'

interface ApplicationFilterBarProps {
  search: string
  status: ApplicationStatus | ''
  loading: boolean
  onSearchChange: (search: string) => void
  onStatusChange: (status: ApplicationStatus | '') => void
  onRefresh: () => void
  onSyncLos?: () => void
  syncing?: boolean
}

export function ApplicationFilterBar({
  search,
  status,
  loading,
  onSearchChange,
  onStatusChange,
  onRefresh,
  onSyncLos,
  syncing = false,
}: ApplicationFilterBarProps) {
  const [localSearch, setLocalSearch] = useState(search)

  // Đồng bộ khi trang cha reset từ khóa (vd: sau khi đồng bộ LOS)
  const [prevSearch, setPrevSearch] = useState(search)
  if (search !== prevSearch) {
    setPrevSearch(search)
    setLocalSearch(search)
  }

  const handleSearchSubmit = (e: React.FormEvent) => {
    e.preventDefault()
    onSearchChange(localSearch)
  }

  return (
    <div className="flex flex-col md:flex-row items-stretch md:items-center justify-between gap-3">
      {/* Search Input dạng pill giống bản mẫu */}
      <form onSubmit={handleSearchSubmit} className="flex-1 max-w-md">
        <div className="relative">
          <input
            type="text"
            value={localSearch}
            onChange={(e) => {
              setLocalSearch(e.target.value)
              if (e.target.value === '') {
                onSearchChange('')
              }
            }}
            placeholder="Tìm theo tên doanh nghiệp, mã số thuế..."
            className="w-full pl-4 pr-10 py-2 rounded-full bg-surface-elevated border border-[#cfdcd7] text-sm text-heading placeholder:text-muted/80 shadow-2xs focus:outline-none focus:ring-2 focus:ring-brand/15 focus:border-brand transition"
          />
          <button
            type="submit"
            className="absolute right-3.5 top-1/2 -translate-y-1/2 text-muted hover:text-heading transition cursor-pointer"
            title="Tìm kiếm"
          >
            <Search className="w-4 h-4" />
          </button>
        </div>
      </form>

      {/* Controls: Filter & Refresh */}
      <div className="flex items-center gap-2.5 flex-wrap">
        <select
          value={status}
          onChange={(e) => onStatusChange(e.target.value as ApplicationStatus | '')}
          className="px-4 py-2 rounded-full bg-surface-elevated border border-[#cfdcd7] text-sm text-heading shadow-2xs focus:outline-none focus:ring-2 focus:ring-brand/15 focus:border-brand cursor-pointer"
        >
          <option value="">Tất cả trạng thái</option>
          <option value="ONBOARDED">Chờ tiếp nhận</option>
          <option value="IN_PROCESSING">Đang thẩm định</option>
          <option value="CLOSED">Đã đóng</option>
        </select>

        <Button variant="outline" onClick={onRefresh} disabled={loading} title="Làm mới" className="px-3">
          <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin text-brand' : 'text-muted'}`} />
        </Button>

        {onSyncLos && (
          <Button onClick={onSyncLos} loading={syncing}>
            Đồng bộ LOS
          </Button>
        )}
      </div>
    </div>
  )
}

