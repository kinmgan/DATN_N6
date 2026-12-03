/**
 * AuditSummaryCards — 6 thẻ KPI cho trang Audit Log.
 *
 * Gọi /audit/external-queries/summary cùng filter hiện tại.
 * Skeleton loading khi đang fetch.
 */

import { useEffect, useState } from 'react'
import { Activity, AlertTriangle, Bot, Database, User, Zap } from 'lucide-react'
import type { AuditLogFilter, AuditSummary } from '@shared/index'
import { auditService } from '@/services/auditService'
import { getErrorMessage } from '@/lib/api-client'

// ─── Types ────────────────────────────────────────────────────────────────────

interface KpiCard {
  label: string
  value: number
  icon: React.ComponentType<{ className?: string }>
  iconCls: string
  bgCls: string
}

// ─── Skeleton ─────────────────────────────────────────────────────────────────

function SkeletonCard() {
  return (
    <div className="bg-page border border-line rounded-lg px-3 py-2 flex items-center gap-2.5 animate-pulse">
      <div className="w-7 h-7 rounded-md bg-surface" />
      <div className="h-5 w-12 bg-surface rounded" />
      
    </div>
  )
}

// ─── Main ─────────────────────────────────────────────────────────────────────

interface Props {
  filter: AuditLogFilter
}

export function AuditSummaryCards({ filter }: Props) {
  const [summary, setSummary] = useState<AuditSummary | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    setLoading(true)
    setError(null)
    auditService
      .getSummary(filter)
      .then(setSummary)
      .catch((e: unknown) => setError(getErrorMessage(e)))
      .finally(() => setLoading(false))
  }, [filter])

  if (loading) {
    return (
      <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-2">
        {Array.from({ length: 6 }).map((_, i) => <SkeletonCard key={i} />)}
      </div>
    )
  }

  if (error || !summary) {
    return (
      <div className="rounded-lg bg-red-50 border border-red-200 text-red-700 text-sm px-4 py-3">
        {error ?? 'Không tải được thống kê'}
      </div>
    )
  }

  const errorTimeout = (summary.by_status['FAILED'] ?? 0) + (summary.by_status['TIMEOUT'] ?? 0)

  const cards: KpiCard[] = [
    {
      label: 'Tổng lượt',
      value: summary.total,
      icon: Activity,
      iconCls: 'text-brand',
      bgCls: 'bg-brand/10',
    },
    {
      label: 'CIC',
      value: summary.by_system['CIC'] ?? 0,
      icon: Database,
      iconCls: 'text-blue-600',
      bgCls: 'bg-blue-50',
    },
    {
      label: 'T24',
      value: summary.by_system['T24'] ?? 0,
      icon: Zap,
      iconCls: 'text-purple-600',
      bgCls: 'bg-purple-50',
    },
    {
      label: 'Chuyên viên',
      value: summary.by_actor['USER'] ?? 0,
      icon: User,
      iconCls: 'text-emerald-600',
      bgCls: 'bg-emerald-50',
    },
    {
      label: 'Trợ lý AI',
      value: summary.by_actor['AGENT'] ?? 0,
      icon: Bot,
      iconCls: 'text-purple-600',
      bgCls: 'bg-purple-50',
    },
    {
      label: 'Lỗi / Quá thời gian',
      value: errorTimeout,
      icon: AlertTriangle,
      iconCls: 'text-red-600',
      bgCls: 'bg-red-50',
    },
  ]

  return (
    <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-2">
      {cards.map((card) => {
        const Icon = card.icon
        return (
          <div
            key={card.label}
            className="bg-page border border-line rounded-lg px-3 py-2 flex items-center gap-2.5 shadow-2xs"
          >
            <div className={`w-7 h-7 shrink-0 rounded-md ${card.bgCls} flex items-center justify-center`}>
              <Icon className={`w-4 h-4 ${card.iconCls}`} />
            </div>
            <div className="min-w-0 leading-tight">
            <div className="text-lg font-bold text-heading font-heading">
              {card.value.toLocaleString('vi-VN')}
            </div>
            <div className="text-xs text-muted truncate">{card.label}</div>
            </div>
          </div>
        )
      })}
    </div>
  )
}
