/**
 * AuditStatusBadge — Tập hợp badge hiển thị trạng thái cho Audit Log.
 *
 * Export:
 *  - SystemBadge   : CIC (xanh dương) / T24 (tím) / fallback (zinc)
 *  - StatusBadge   : SUCCESS / FAILED / NOT_FOUND / TIMEOUT
 *  - ActorBadge    : USER (avatar + tên) / AGENT (badge tím + run_id rút gọn + copy)
 */

import { useState } from 'react'
import { Bot, Check, Copy, User } from 'lucide-react'
import type { AuditActorType, AuditResponseStatus, AuditUserRef } from '@shared/index'

// ─── SystemBadge ──────────────────────────────────────────────────────────────

const SYSTEM_STYLES: Record<string, string> = {
  CIC: 'bg-blue-50 text-blue-700 border-blue-200',
  T24: 'bg-purple-50 text-purple-700 border-purple-200',
}

export function SystemBadge({ systemCode }: { systemCode: string }) {
  const cls = SYSTEM_STYLES[systemCode.toUpperCase()] ?? 'bg-surface text-muted border-line'
  return (
    <span
      className={`inline-flex items-center px-2 py-0.5 rounded-full text-xs font-semibold border ${cls}`}
    >
      {systemCode}
    </span>
  )
}

// ─── StatusBadge ──────────────────────────────────────────────────────────────

const STATUS_STYLES: Record<AuditResponseStatus, string> = {
  SUCCESS:   'bg-emerald-50 text-emerald-700 border-emerald-200',
  FAILED:    'bg-red-50 text-red-700 border-red-200',
  NOT_FOUND: 'bg-amber-50 text-amber-700 border-amber-200',
  TIMEOUT:   'bg-orange-50 text-orange-700 border-orange-200',
}

const STATUS_LABEL: Record<AuditResponseStatus, string> = {
  SUCCESS:   'Thành công',
  FAILED:    'Lỗi',
  NOT_FOUND: 'Không tìm thấy',
  TIMEOUT:   'Timeout',
}

export function StatusBadge({ status }: { status: AuditResponseStatus | null | undefined }) {
  if (!status) {
    return (
      <span className="inline-flex items-center px-2 py-0.5 rounded-full text-xs font-semibold border bg-surface text-muted border-line">
        —
      </span>
    )
  }
  const cls = STATUS_STYLES[status] ?? 'bg-surface text-muted border-line'
  return (
    <span
      className={`inline-flex items-center px-2 py-0.5 rounded-full text-xs font-semibold border ${cls}`}
    >
      {STATUS_LABEL[status] ?? status}
    </span>
  )
}

// ─── ActorBadge ───────────────────────────────────────────────────────────────

interface ActorBadgeProps {
  actorType: AuditActorType
  user?: AuditUserRef | null
  runId?: string | null
}

export function ActorBadge({ actorType, user, runId }: ActorBadgeProps) {
  const [copied, setCopied] = useState(false)

  const handleCopy = (e: React.MouseEvent) => {
    e.stopPropagation()
    if (!runId) return
    void navigator.clipboard.writeText(runId).then(() => {
      setCopied(true)
      setTimeout(() => setCopied(false), 1500)
    })
  }

  if (actorType === 'USER') {
    return (
      <span className="inline-flex items-center gap-1.5">
        <span className="w-5 h-5 rounded-full bg-brand/10 border border-brand/30 flex items-center justify-center">
          <User className="w-3 h-3 text-brand" />
        </span>
        <span className="text-xs font-medium text-heading">
          {user?.full_name ?? user?.username ?? 'Chuyên viên'}
        </span>
      </span>
    )
  }

  // AGENT
  const short = runId ? `…${runId.slice(-8)}` : 'AI Agent'
  return (
    <span className="inline-flex items-center gap-1.5">
      <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-xs font-semibold border bg-purple-50 text-purple-700 border-purple-200">
        <Bot className="w-3 h-3" />
        AI Agent
      </span>
      {runId && (
        <span className="inline-flex items-center gap-1 font-mono text-[11px] text-muted">
          <span title={runId}>{short}</span>
          <button
            type="button"
            onClick={handleCopy}
            title="Copy run_id"
            className="ml-0.5 text-muted hover:text-heading transition cursor-pointer"
          >
            {copied ? <Check className="w-3 h-3 text-emerald-600" /> : <Copy className="w-3 h-3" />}
          </button>
        </span>
      )}
    </span>
  )
}
