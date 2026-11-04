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

  const handleSearchSubmit = (e: React.FormEvent) => {
    e.preventDefault()
    onSearchChange(localSearch)
  }

  return (
    <div className="flex flex-col md:flex-row items-stretch md:items-center justify-between gap-4">
      {/* Search Input matching sketch: "Tìm kiếm theo id, tên cty" */}
      <form onSubmit={handleSearchSubmit} className="flex-1 max-w-xl">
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
            placeholder="Tìm kiếm theo id, tên cty"
            className="w-full pl-4 pr-10 py-2.5 rounded-lg bg-zinc-900 border border-zinc-700 text-sm text-zinc-100 placeholder-zinc-500 focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-blue-500 transition shadow-inner"
          />
          <button
            type="submit"
            className="absolute right-2.5 top-1/2 -translate-y-1/2 text-zinc-400 hover:text-zinc-200 transition"
            title="Tìm kiếm"
          >
            <Search className="w-4 h-4" />
          </button>
        </div>
      </form>

      {/* Controls: Filter & Refresh */}
      <div className="flex items-center gap-3">
        {/* Status select filter */}
        <select
          value={status}
          onChange={(e) => onStatusChange(e.target.value as ApplicationStatus | '')}
          className="px-3 py-2.5 rounded-lg bg-zinc-900 border border-zinc-700 text-sm text-zinc-300 focus:outline-none focus:ring-2 focus:ring-blue-500"
        >
          <option value="">Tất cả trạng thái</option>
          <option value="ONBOARDED">Onboard</option>
          <option value="IN_PROCESSING">Waiting / Đang xử lý</option>
          <option value="CLOSED">Đã đóng</option>
        </select>

        {/* Refresh Button matching sketch */}
        <button
          type="button"
          onClick={onRefresh}
          disabled={loading}
          className="inline-flex items-center gap-2 px-5 py-2.5 rounded-lg text-sm font-semibold border border-zinc-700 bg-zinc-900 text-zinc-100 hover:bg-zinc-800 hover:border-zinc-600 transition shadow-sm disabled:opacity-50"
        >
          <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin text-blue-400' : 'text-zinc-400'}`} />
          Refresh
        </button>

        {onSyncLos && (
          <Button
            variant="outline"
            onClick={onSyncLos}
            loading={syncing}
            className="text-xs border-dashed border-zinc-700 text-zinc-400 hover:text-zinc-200"
          >
            Đồng bộ LOS
          </Button>
        )}
      </div>
    </div>
  )
}

