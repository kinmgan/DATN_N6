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
    <div className="flex items-center justify-end gap-3 text-sm text-body">
      <span className="font-medium text-muted">Trang</span>

      <div className="inline-flex items-center border border-line rounded-lg overflow-hidden bg-page shadow-2xs">
        {/* Prev Button `<` */}
        <button
          type="button"
          onClick={handlePrev}
          disabled={currentPage <= 1}
          className="px-2.5 py-1.5 border-r border-line text-muted hover:text-heading hover:bg-surface disabled:opacity-40 disabled:cursor-not-allowed transition cursor-pointer"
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
              {showEllipsis && <span className="px-2 text-muted">…</span>}
              <button
                type="button"
                onClick={() => onPageChange((p - 1) * limit)}
                className={`min-w-8 px-2.5 py-1.5 text-center text-xs font-semibold border-r border-line last:border-r-0 transition cursor-pointer ${
                  isCurrent
                    ? 'bg-brand text-brand-foreground'
                    : 'text-body hover:bg-surface hover:text-heading'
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
          className="px-2.5 py-1.5 text-muted hover:text-heading hover:bg-surface disabled:opacity-40 disabled:cursor-not-allowed transition cursor-pointer"
          title="Trang sau"
        >
          <ChevronRight className="w-4 h-4" />
        </button>
      </div>

      <span className="text-xs text-muted ml-1">
        (Tổng: {total} hồ sơ)
      </span>
    </div>
  )
}

