import { useState } from 'react'
import { ChevronLeft, ChevronRight } from 'lucide-react'
import { PAGE_SIZE_OPTIONS } from '@/components/ui/paginationConfig'
import { Select } from '@/components/ui/primitives'


interface PaginationProps {
  total: number
  offset: number
  limit: number
  /** Nhãn đơn vị hiển thị cạnh tổng, ví dụ "hồ sơ", "tài liệu" */
  unit: string
  onPageChange: (newOffset: number) => void
  onLimitChange: (newLimit: number) => void
}

/** Phân trang dùng chung: số trang, Rows per page, Go to page. Đổi số dòng sẽ về trang 1. */
export function Pagination({ total, offset, limit, unit, onPageChange, onLimitChange }: PaginationProps) {
  const totalPages = Math.max(1, Math.ceil(total / limit))
  const currentPage = Math.min(Math.floor(offset / limit) + 1, totalPages)
  const [goTo, setGoTo] = useState('')

  const pages: number[] = []
  for (let i = 1; i <= totalPages; i++) {
    if (i === 1 || i === totalPages || (i >= currentPage - 2 && i <= currentPage + 2)) pages.push(i)
  }

  const goToPage = (page: number) => {
    const clamped = Math.min(Math.max(1, page), totalPages)
    onPageChange((clamped - 1) * limit)
  }

  const submitGoTo = () => {
    const page = Number(goTo)
    if (!goTo || !Number.isInteger(page)) return
    goToPage(page)
    setGoTo('')
  }

  return (
    <div className="flex flex-wrap items-center justify-end gap-x-4 gap-y-2 text-sm text-body">
      <span className="text-xs text-muted">
        Tổng: {total} {unit}
      </span>

      <div className="flex items-center gap-2">
        <span className="text-xs text-muted">Rows per page</span>
        <div className="w-24">
          <Select
            value={String(limit)}
            onChange={(e) => onLimitChange(Number(e.target.value))}
            className="rounded-lg px-3 py-1.5 text-xs"
          >
            {PAGE_SIZE_OPTIONS.map((n) => (
              <option key={n} value={String(n)}>
                {n}
              </option>
            ))}
          </Select>
        </div>
      </div>

      <div className="inline-flex items-center border border-line rounded-lg overflow-hidden bg-page shadow-2xs">
        <button
          type="button"
          onClick={() => goToPage(currentPage - 1)}
          disabled={currentPage <= 1}
          className="px-2.5 py-1.5 border-r border-line text-muted hover:text-heading hover:bg-surface disabled:opacity-40 disabled:cursor-not-allowed transition cursor-pointer"
          title="Trang trước"
        >
          <ChevronLeft className="w-4 h-4" />
        </button>

        {pages.map((p, idx) => {
          const prevP = pages[idx - 1]
          const showEllipsis = prevP && p - prevP > 1
          return (
            <div key={p} className="inline-flex items-center">
              {showEllipsis && <span className="px-2 text-muted">…</span>}
              <button
                type="button"
                onClick={() => goToPage(p)}
                className={`min-w-8 px-2.5 py-1.5 text-center text-xs font-semibold border-r border-line transition cursor-pointer ${
                  p === currentPage
                    ? 'bg-brand text-brand-foreground'
                    : 'text-body hover:bg-surface hover:text-heading'
                }`}
              >
                {p}
              </button>
            </div>
          )
        })}

        <button
          type="button"
          onClick={() => goToPage(currentPage + 1)}
          disabled={currentPage >= totalPages}
          className="px-2.5 py-1.5 text-muted hover:text-heading hover:bg-surface disabled:opacity-40 disabled:cursor-not-allowed transition cursor-pointer"
          title="Trang sau"
        >
          <ChevronRight className="w-4 h-4" />
        </button>
      </div>

      <form
        className="flex items-center gap-2"
        onSubmit={(e) => {
          e.preventDefault()
          submitGoTo()
        }}
      >
        <label htmlFor="pagination-go-to" className="text-xs text-muted">
          Go to page
        </label>
        <input
          id="pagination-go-to"
          type="text"
          inputMode="numeric"
          value={goTo}
          onChange={(e) => setGoTo(e.target.value.replace(/\D/g, ''))}
          placeholder={`1-${totalPages}`}
          className="w-16 px-2 py-1.5 rounded-lg border border-line bg-page text-xs text-heading text-center focus:outline-none focus:ring-2 focus:ring-brand/15 focus:border-brand"
        />
      </form>
    </div>
  )
}
