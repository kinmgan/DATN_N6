import { ChevronLeft, ChevronRight } from 'lucide-react'

interface ApplicationPaginationProps {
  total: number
  offset: number
  limit: number
  onPageChange: (newOffset: number) => void
}

export function ApplicationPagination({
  total,
  offset,
  limit,
  onPageChange,
}: ApplicationPaginationProps) {
  const totalPages = Math.max(1, Math.ceil(total / limit))
  const currentPage = Math.floor(offset / limit) + 1

  const pages: number[] = []
  for (let i = 1; i <= totalPages; i++) {
    // Hiển thị các trang gần trang hiện tại
    if (i === 1 || i === totalPages || (i >= currentPage - 2 && i <= currentPage + 2)) {
      pages.push(i)
    }
  }

  const handlePrev = () => {
    if (currentPage > 1) {
      onPageChange((currentPage - 2) * limit)
    }
  }

  const handleNext = () => {
    if (currentPage < totalPages) {
      onPageChange(currentPage * limit)
    }
  }

  return (
    <div className="flex items-center justify-end gap-3 text-sm text-zinc-300">
      <span className="font-medium text-zinc-400">Trang</span>

      <div className="inline-flex items-center border border-zinc-700 rounded-lg overflow-hidden bg-zinc-900 shadow-sm">
        {/* Prev Button `<` */}
        <button
          type="button"
          onClick={handlePrev}
          disabled={currentPage <= 1}
          className="px-2.5 py-1.5 border-r border-zinc-700 text-zinc-400 hover:text-zinc-100 hover:bg-zinc-800 disabled:opacity-40 disabled:cursor-not-allowed transition"
          title="Trang trước"
        >
          <ChevronLeft className="w-4 h-4" />
        </button>

        {/* Page numbers: 1 2 ... */}
        {pages.map((p, idx) => {
          const isCurrent = p === currentPage
          const prevP = pages[idx - 1]
          const showEllipsis = prevP && p - prevP > 1

          return (
            <div key={p} className="inline-flex items-center">
              {showEllipsis && <span className="px-2 text-zinc-500">…</span>}
              <button
                type="button"
                onClick={() => onPageChange((p - 1) * limit)}
                className={`min-w-8 px-2.5 py-1.5 text-center text-xs font-semibold border-r border-zinc-700 last:border-r-0 transition ${
                  isCurrent
                    ? 'bg-blue-600 text-white'
                    : 'text-zinc-300 hover:bg-zinc-800 hover:text-white'
                }`}
              >
                {p}
              </button>
            </div>
          )
        })}

        {/* Next Button `>` */}
        <button
          type="button"
          onClick={handleNext}
          disabled={currentPage >= totalPages}
          className="px-2.5 py-1.5 text-zinc-400 hover:text-zinc-100 hover:bg-zinc-800 disabled:opacity-40 disabled:cursor-not-allowed transition"
          title="Trang sau"
        >
          <ChevronRight className="w-4 h-4" />
        </button>
      </div>

      <span className="text-xs text-zinc-500 ml-1">
        (Tổng: {total} hồ sơ)
      </span>
    </div>
  )
}

