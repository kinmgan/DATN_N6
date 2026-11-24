/**
 * KpiCard — Thẻ số liệu gọn: icon trái, số + nhãn phải.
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
  colorClass: string   // e.g. "text-blue-600"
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
    <div className="bg-white border border-slate-200/80 shadow-sm rounded-xl px-4 py-3 flex items-center gap-3 hover:border-blue-300 hover:shadow-md transition h-full">
      <div className={`w-11 h-11 rounded-xl flex items-center justify-center shrink-0 ${iconBg}`}>
        <Icon className="w-5 h-5" />
      </div>

      {loading ? (
        <div className="space-y-2 animate-pulse flex-1">
          <div className="h-6 w-16 bg-slate-100 rounded" />
          <div className="h-3 w-24 bg-slate-100 rounded" />
        </div>
      ) : (
        <div className="min-w-0">
          <div className={`text-2xl leading-none font-bold font-heading ${colorClass.split(' ')[0]}`}>
            {value !== null ? value.toLocaleString() : '—'}
          </div>
          <div className="text-sm font-medium text-heading mt-1 truncate">{label}</div>
          {sublabel && <div className="text-[11px] text-muted truncate">{sublabel}</div>}
        </div>
      )}
    </div>
  )

  if (linkTo) {
    return (
      <Link to={linkTo} className="block h-full">
        {inner}
      </Link>
    )
  }
  return inner
}
