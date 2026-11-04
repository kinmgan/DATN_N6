/**
 * Thanh phân trang
 */

import { ChevronLeft, ChevronRight } from 'lucide-react'

interface Props {
  total: number
  offset: number
  limit: number
  onPageChange: (newOffset: number) => void
}

export function Pagination({ total, offset, limit, onPageChange }: Props) {
  const currentPage = Math.floor(offset / limit) + 1
  const totalPages = Math.max(1, Math.ceil(total / limit))
  const hasPrev = offset > 0
  const hasNext = offset + limit < total

  if (totalPages <= 1) return null

  return (
    <div className="flex items-center justify-between text-sm text-zinc-400">
      <span>
        {offset + 1}–{Math.min(offset + limit, total)} / {total} tài khoản
      </span>
      <div className="flex items-center gap-1">
        <button
          disabled={!hasPrev}
          onClick={() => onPageChange(Math.max(0, offset - limit))}
          className="p-1.5 rounded-md hover:bg-zinc-800 disabled:opacity-30 disabled:cursor-not-allowed transition-colors"
        >
          <ChevronLeft className="w-4 h-4" />
        </button>
        <span className="px-3 py-1 rounded-md bg-zinc-800 text-zinc-300 text-xs font-medium">
          {currentPage} / {totalPages}
        </span>
        <button
          disabled={!hasNext}
          onClick={() => onPageChange(offset + limit)}
          className="p-1.5 rounded-md hover:bg-zinc-800 disabled:opacity-30 disabled:cursor-not-allowed transition-colors"
        >
          <ChevronRight className="w-4 h-4" />
        </button>
      </div>
    </div>
  )
}

