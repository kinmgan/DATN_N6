/**
 * KpiCard — Zone A: Thẻ số liệu tổng hợp.
 * Hiển thị icon, label, giá trị số, và phụ đề tùy chọn.
 * Hỗ trợ skeleton loading state.
 */
import type { LucideIcon } from 'lucide-react'
import { Link } from 'react-router'

interface KpiCardProps {
  icon: LucideIcon
  label: string
  value: number | null
  sublabel?: string
  linkTo?: string
  colorClass: string   // e.g. "text-blue-600 bg-blue-50 border-blue-200"
  iconBg: string       // e.g. "bg-blue-100 text-blue-600"
  loading?: boolean
}

export function KpiCard({
  icon: Icon,
  label,
  value,
  sublabel,
  linkTo,
  colorClass,
  iconBg,
  loading = false,
}: KpiCardProps) {
  const inner = (
    <div className="bg-surface border border-line rounded-xl p-5 flex flex-col gap-3 hover:border-opacity-80 transition-colors h-full">
      <div className="flex items-start justify-between">
        <div className={`p-2.5 rounded-lg ${iconBg}`}>
          <Icon className="w-5 h-5" />
        </div>
        {linkTo && (
          <span className="text-xs text-muted">→ Xem</span>
        )}
      </div>

      {loading ? (
        <div className="space-y-2 animate-pulse">
          <div className="h-8 w-24 bg-line rounded" />
          <div className="h-4 w-32 bg-line rounded" />
        </div>
      ) : (
        <div>
          <div className={`text-3xl font-bold font-heading ${colorClass.split(' ')[0]}`}>
            {value !== null ? value.toLocaleString() : '—'}
          </div>
          <div className="text-sm font-medium text-heading mt-0.5">{label}</div>
          {sublabel && <div className="text-xs text-muted mt-0.5">{sublabel}</div>}
        </div>
      )}
    </div>
  )

  if (linkTo) {
    return (
      <Link to={linkTo} className="block">
        {inner}
      </Link>
    )
  }
  return inner
}
