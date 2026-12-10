/**
 * KpiCard — Thẻ số liệu: chip icon ở góc trái, mũi tên nhỏ ở góc phải, số lớn rồi nhãn.
 * Mọi thẻ dùng chung một họ màu (chỉ đổi tông chip) để dashboard không bị "sặc sỡ".
 */
import type { LucideIcon } from 'lucide-react'
import { Link } from 'react-router'

interface KpiCardProps {
  icon: LucideIcon
  label: string
  value: number | null
  sublabel?: string
  linkTo?: string
  chipClass?: string
  loading?: boolean
}

export function KpiCard({ icon: Icon, label, value, linkTo, loading = false }: KpiCardProps) {
  const inner = (
    <div className="group bg-surface-elevated border border-[#d8e3df] shadow-[0_3px_14px_rgba(15,45,59,0.045)] rounded-2xl px-5 py-4 h-full flex items-start justify-between gap-3 hover:border-brand/50 hover:shadow-[0_5px_18px_rgba(15,45,59,0.07)] transition">
      {loading ? (
        <div className="space-y-2 animate-pulse py-1">
          <div className="h-7 w-16 bg-surface rounded" />
          <div className="h-3.5 w-24 bg-surface rounded" />
        </div>
      ) : (
        <div>
          <div className="text-[28px] leading-tight font-medium font-heading text-heading tabular-nums">
            {value !== null ? value.toLocaleString('vi-VN') : '—'}
          </div>
          <div className="text-[13.5px] text-body mt-1.5 group-hover:text-heading transition-colors">
            {label}
          </div>
        </div>
      )}

      <Icon className="w-6 h-6 stroke-[1.6] text-heading/70 group-hover:text-brand transition-colors mt-1 shrink-0" />
    </div>
  )

  return linkTo ? (
    <Link to={linkTo} className="block h-full">
      {inner}
    </Link>
  ) : (
    inner
  )
}
