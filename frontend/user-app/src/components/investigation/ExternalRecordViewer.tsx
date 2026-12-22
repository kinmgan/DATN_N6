import { useEffect, useState, type ReactNode } from 'react'
import { ArrowLeft, Code2, X } from 'lucide-react'
import type { ExternalQueryRecordDetailOut } from '@shared/index'
import { getErrorMessage } from '@/lib/api-client'
import { externalQueryService } from '@/services/external-query.service'

export interface ExternalRecordViewerProps {
  workspaceId: string
  recordId: string
  onBackToSearch?: () => void
  onClose: () => void
}

type Obj = Record<string, unknown>

const isObj = (v: unknown): v is Obj => typeof v === 'object' && v !== null && !Array.isArray(v)
const asArray = (v: unknown): Obj[] => (Array.isArray(v) ? v.filter(isObj) : [])

function text(v: unknown): string {
  if (v === null || v === undefined || v === '') return '—'
  return String(v)
}

function money(v: unknown): string {
  if (v === null || v === undefined || v === '') return '—'
  const n = Number(v)
  return Number.isFinite(n) ? `${n.toLocaleString('vi-VN')} ₫` : String(v)
}

function pick(obj: Obj, ...keys: string[]): unknown {
  for (const k of keys) if (obj[k] !== undefined && obj[k] !== null) return obj[k]
  return undefined
}

function formatDateTimeVN(iso: string): string {
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return iso
  const pad = (n: number) => String(n).padStart(2, '0')
  return `${pad(d.getHours())}:${pad(d.getMinutes())} · ${pad(d.getDate())}/${pad(d.getMonth() + 1)}/${d.getFullYear()}`
}

function formatIsoDateVN(iso?: string | null): string {
  if (!iso) return '—'
  const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(iso.trim())
  if (!m) return iso
  return `${m[3]}/${m[2]}/${m[1]}`
}

export interface ExternalMetaBarProps {
  status?: string | null
  queriedAt: string
  lookupKey: string
  lookupLabel?: string
  sourceLabel?: { text: string; fresh?: boolean }
  badge?: string
  startDate?: string | null
  endDate?: string | null
  showRaw: boolean
  onToggleRaw: () => void
}

export function ExternalMetaBar({
  status,
  queriedAt,
  lookupKey,
  lookupLabel,
  sourceLabel,
  badge,
  startDate,
  endDate,
  showRaw,
  onToggleRaw,
}: ExternalMetaBarProps) {
  return (
    <div className="flex flex-wrap items-center justify-between gap-2 border-b border-silver-light/80 pb-3 text-xs text-muted">
      <div className="flex flex-wrap items-center gap-x-2 gap-y-1">
        <StatusIndicator status={status} />
        {sourceLabel && (
          <>
            <span aria-hidden="true" className="text-silver">
              ·
            </span>
            <span className={sourceLabel.fresh ? 'font-medium text-emerald-700' : 'text-muted'}>
              {sourceLabel.text}
            </span>
          </>
        )}
        <span aria-hidden="true" className="text-silver">
          ·
        </span>
        <span className="tabular-nums">{formatDateTimeVN(queriedAt)}</span>
        <span aria-hidden="true" className="text-silver">
          ·
        </span>
        <span>
          {lookupLabel ? `${lookupLabel} ` : ''}
          <span className="font-mono font-medium text-body">{lookupKey}</span>
        </span>
        {badge && (
          <>
            <span aria-hidden="true" className="text-silver">
              ·
            </span>
            <span className="rounded-full bg-surface px-2 py-0.5 text-[11px] text-body">{badge}</span>
          </>
        )}
        {(startDate || endDate) && (
          <>
            <span aria-hidden="true" className="text-silver">
              ·
            </span>
            <span className="tabular-nums text-body">
              {formatIsoDateVN(startDate)} → {formatIsoDateVN(endDate)}
            </span>
          </>
        )}
      </div>

      <button
        type="button"
        onClick={onToggleRaw}
        className="inline-flex items-center gap-1 rounded-md px-2 py-1 text-xs font-medium text-muted transition-colors hover:bg-surface hover:text-heading"
      >
        <Code2 className="h-3.5 w-3.5" />
        {showRaw ? 'Ẩn Raw JSON' : 'Raw JSON'}
      </button>
    </div>
  )
}

export function StatusIndicator({ status }: { status?: string | null }) {
  const normalized = (status ?? '').toUpperCase()
  if (normalized === 'SUCCESS' || normalized === 'OK') {
    return (
      <span className="inline-flex items-center gap-1.5 font-medium text-emerald-700">
        <span className="h-1.5 w-1.5 rounded-full bg-emerald-500" />
        Thành công
      </span>
    )
  }
  if (normalized === 'FAILED' || normalized === 'ERROR') {
    return (
      <span className="inline-flex items-center gap-1.5 font-medium text-rose-700">
        <span className="h-1.5 w-1.5 rounded-full bg-rose-500" />
        Thất bại
      </span>
    )
  }
  if (normalized === 'PENDING') {
    return (
      <span className="inline-flex items-center gap-1.5 font-medium text-amber-700">
        <span className="h-1.5 w-1.5 rounded-full bg-amber-500" />
        Đang xử lý
      </span>
    )
  }
  return (
    <span className="inline-flex items-center gap-1.5 font-medium text-body">
      <span className="h-1.5 w-1.5 rounded-full bg-silver" />
      {text(status)}
    </span>
  )
}

function DebtGroupBadge({ value }: { value: unknown }) {
  if (value === null || value === undefined || value === '') {
    return <span className="font-normal text-muted">—</span>
  }
  const raw = String(value).trim()
  const num = Number(raw)
  const label = Number.isFinite(num) ? `Nhóm ${num}` : raw

  let cls = 'bg-surface text-body'
  if (num === 1) cls = 'bg-emerald-50 text-emerald-700 ring-1 ring-inset ring-emerald-200/80'
  else if (num === 2) cls = 'bg-amber-50 text-amber-700 ring-1 ring-inset ring-amber-200/80'
  else if (num >= 3) cls = 'bg-rose-50 text-rose-700 ring-1 ring-inset ring-rose-200/80'

  return (
    <span
      className={`inline-flex items-center whitespace-nowrap rounded-full px-2 py-0.5 text-xs font-medium ${cls}`}
    >
      {label}
    </span>
  )
}

function OverdueValue({ value }: { value: unknown }) {
  if (value === null || value === undefined || value === '') {
    return <span className="font-normal text-muted">—</span>
  }
  const n = Number(value)
  if (!Number.isFinite(n)) return <span>{String(value)}</span>
  if (n > 0) return <span className="text-rose-600">{n} ngày</span>
  return <span className="text-emerald-700">0 ngày</span>
}

function MetricValue({ value, emphasize }: { value: ReactNode; emphasize?: boolean }) {
  if (value === '—' || value === null || value === undefined || value === '') {
    return <span className="font-normal text-muted">—</span>
  }
  return <span className={emphasize ? 'text-heading' : undefined}>{value}</span>
}

export function StatCard({
  label,
  value,
  emphasize,
}: {
  label: string
  value: ReactNode
  emphasize?: boolean
}) {
  return (
    <div className="min-w-0 bg-surface-elevated px-3.5 py-3">
      <p className="truncate text-[11px] font-medium uppercase tracking-wider text-muted">{label}</p>
      <div
        className={`mt-1.5 whitespace-nowrap font-semibold tracking-tight tabular-nums text-heading ${
          emphasize ? 'text-base @3xl:text-lg' : 'text-[15px] @3xl:text-base'
        }`}
      >
        <MetricValue value={value} emphasize={emphasize} />
      </div>
    </div>
  )
}

function MetricStrip({ children }: { children: ReactNode }) {
  return (
    <div className="grid grid-cols-2 gap-px overflow-hidden rounded-xl border border-silver-light/90 bg-silver-light/80 @3xl:grid-cols-4">
      {children}
    </div>
  )
}

interface TableColumn {
  key: string
  label: string
  align?: 'left' | 'right' | 'center'
  kind?: 'money' | 'debt-group' | 'mono' | 'date' | 'direction' | 'text'
}

function Table({ title, columns, rows }: { title: string; columns: TableColumn[]; rows: Obj[] }) {
  if (rows.length === 0) return null
  return (
    <section className="space-y-2">
      <div className="flex items-center justify-between">
        <h4 className="text-xs font-semibold tracking-tight text-heading">{title}</h4>
        <span className="text-[11px] text-muted">{rows.length} mục</span>
      </div>
      <div className="overflow-x-auto rounded-xl border border-silver-light/90 bg-surface-elevated">
        <table className="w-full text-xs">
          <thead className="border-b border-silver-light/90 bg-surface/50 text-[11px] uppercase tracking-wider text-muted">
            <tr>
              {columns.map((col) => (
                <th
                  key={col.key}
                  className={`whitespace-nowrap px-3.5 py-2.5 font-medium ${
                    col.align === 'right'
                      ? 'text-right'
                      : col.align === 'center'
                        ? 'text-center'
                        : 'text-left'
                  }`}
                >
                  {col.label}
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-silver-light/60">
            {rows.map((row, i) => (
              <tr key={i} className="transition-colors hover:bg-surface/40">
                {columns.map((col) => {
                  const raw = row[col.key]
                  let content: ReactNode
                  if (col.kind === 'money') {
                    content = money(raw)
                  } else if (col.kind === 'debt-group') {
                    content = <DebtGroupBadge value={raw} />
                  } else if (col.kind === 'date') {
                    content = formatIsoDateVN(raw ? String(raw) : null)
                  } else if (col.kind === 'direction') {
                    const dir = String(raw ?? '').toUpperCase()
                    content =
                      dir === 'CREDIT' ? (
                        <span className="inline-flex whitespace-nowrap rounded-full bg-emerald-50 px-2 py-0.5 text-[11px] font-medium text-emerald-700">
                          Ghi Có
                        </span>
                      ) : dir === 'DEBIT' ? (
                        <span className="inline-flex whitespace-nowrap rounded-full bg-rose-50 px-2 py-0.5 text-[11px] font-medium text-rose-700">
                          Ghi Nợ
                        </span>
                      ) : (
                        text(raw)
                      )
                  } else {
                    content = text(raw)
                  }

                  const alignCls =
                    col.align === 'right'
                      ? 'text-right'
                      : col.align === 'center'
                        ? 'text-center'
                        : 'text-left'
                  const styleCls =
                    col.kind === 'money'
                      ? 'whitespace-nowrap font-medium tabular-nums text-heading'
                      : col.kind === 'mono'
                        ? 'whitespace-nowrap font-mono text-heading'
                        : col.kind === 'date'
                          ? 'whitespace-nowrap tabular-nums text-muted'
                          : col.kind === 'debt-group' || col.kind === 'direction'
                            ? 'whitespace-nowrap'
                            : 'text-body'

                  return (
                    <td key={col.key} className={`px-3.5 py-2.5 ${alignCls} ${styleCls}`}>
                      {content}
                    </td>
                  )
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  )
}

export function CicBody({ result }: { result: Obj }) {
  const debts = asArray(pick(result, 'debts', 'loans', 'credit_institutions'))
  const offBalance = asArray(pick(result, 'off_balance', 'off_balance_obligations', 'lc_guarantees'))
  const inquiries = asArray(pick(result, 'inquiries', 'inquiry_history', 'recent_inquiries'))
  const total =
    pick(result, 'total_debt', 'total_outstanding') ??
    (debts.length
      ? debts.reduce((s, d) => s + (Number(pick(d, 'balance', 'outstanding')) || 0), 0)
      : undefined)

  return (
    <div className="space-y-5">
      <MetricStrip>
        <StatCard label="Điểm tín dụng" value={text(pick(result, 'credit_score', 'score'))} />
        <StatCard label="Hạng tín nhiệm" value={text(pick(result, 'rating', 'credit_rating'))} />
        <StatCard
          label="Nhóm nợ hiện tại"
          value={<DebtGroupBadge value={pick(result, 'risk_group', 'debt_group')} />}
        />
        <StatCard label="Tổng dư nợ" value={money(total)} emphasize />
      </MetricStrip>

      <Table
        title="Dư nợ tại từng TCTD"
        columns={[
          { key: 'lender', label: 'Tổ chức tín dụng' },
          { key: 'group', label: 'Nhóm nợ', align: 'center', kind: 'debt-group' },
          { key: 'balance', label: 'Dư nợ', align: 'right', kind: 'money' },
        ]}
        rows={debts}
      />
      <Table
        title="Nghĩa vụ ngoại bảng (L/C, bảo lãnh)"
        columns={[
          { key: 'type', label: 'Loại' },
          { key: 'lender', label: 'TCTD' },
          { key: 'amount', label: 'Giá trị', align: 'right', kind: 'money' },
        ]}
        rows={offBalance}
      />
      <Table
        title="Lịch sử tra cứu"
        columns={[
          { key: 'date', label: 'Ngày', kind: 'date' },
          { key: 'institution', label: 'Đơn vị tra cứu' },
        ]}
        rows={inquiries}
      />
    </div>
  )
}

export function T24Body({ result }: { result: unknown }) {
  // response_result có thể là 1 object {accounts, summary} hoặc 1 mảng tài khoản
  const root = isObj(result) ? result : {}
  const accounts = Array.isArray(result) ? asArray(result) : asArray(pick(root, 'accounts'))
  const summary = isObj(root.summary) ? root.summary : {}
  const totalBalance =
    pick(summary, 'total_balance') ?? accounts.reduce((s, a) => s + (Number(a.balance) || 0), 0)
  const transactions = accounts.flatMap((a) => asArray(a.transactions))
  const collaterals = asArray(pick(root, 'collaterals', 'collateral'))

  return (
    <div className="space-y-5">
      <MetricStrip>
        <StatCard label="Tổng số dư CASA" value={money(totalBalance)} emphasize />
        <StatCard label="Doanh số ghi Có 12T" value={money(pick(summary, 'credit_turnover_12m'))} />
        <StatCard label="Số ngày quá hạn" value={<OverdueValue value={pick(summary, 'overdue_days')} />} />
        <StatCard label="Số tài khoản" value={accounts.length} />
      </MetricStrip>

      <Table
        title="Tài khoản / Hạn mức & dư nợ nội bộ"
        columns={[
          { key: 'account_no', label: 'Số tài khoản', kind: 'mono' },
          { key: 'currency', label: 'Tiền tệ', align: 'center' },
          { key: 'balance', label: 'Số dư', align: 'right', kind: 'money' },
        ]}
        rows={accounts}
      />
      <Table
        title="Danh mục TSBĐ"
        columns={[
          { key: 'description', label: 'Tài sản' },
          { key: 'value', label: 'Giá trị', align: 'right', kind: 'money' },
        ]}
        rows={collaterals}
      />
      <Table
        title="Sao kê giao dịch"
        columns={[
          { key: 'date', label: 'Ngày', kind: 'date' },
          { key: 'direction', label: 'Loại', align: 'center', kind: 'direction' },
          { key: 'description', label: 'Diễn giải' },
          { key: 'amount', label: 'Số tiền', align: 'right', kind: 'money' },
        ]}
        rows={transactions}
      />
    </div>
  )
}

export function ExternalRecordViewer({
  workspaceId,
  recordId,
  onBackToSearch,
  onClose,
}: ExternalRecordViewerProps) {
  const [record, setRecord] = useState<ExternalQueryRecordDetailOut | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [showRaw, setShowRaw] = useState(false)

  useEffect(() => {
    let cancelled = false
    externalQueryService
      .getRecordDetail(workspaceId, recordId)
      .then((data) => {
        if (!cancelled) setRecord(data)
      })
      .catch((err: unknown) => {
        if (!cancelled) setError(getErrorMessage(err, 'Không tải được bản ghi tra cứu'))
      })
      .finally(() => {
        if (!cancelled) setLoading(false)
      })
    return () => {
      cancelled = true
    }
  }, [workspaceId, recordId])

  const result = record?.response_result
  const isCic = record?.system_code === 'CIC'

  return (
    <div className="@container flex h-full min-h-0 flex-col bg-surface-elevated">
      <div className="flex items-center gap-2 border-b border-silver-light px-4 py-2.5">
        {onBackToSearch && (
          <button
            type="button"
            onClick={onBackToSearch}
            className="inline-flex items-center gap-1 rounded-lg px-2 py-1 text-xs font-medium text-body transition-colors hover:bg-surface cursor-pointer"
          >
            <ArrowLeft className="h-3.5 w-3.5" /> Tra cứu nguồn
          </button>
        )}
        <p className="flex-1 truncate text-sm font-semibold text-heading">
          {record ? `${record.system_name} (${record.system_code})` : 'Bản ghi hệ thống ngoài'}
        </p>
        <button
          type="button"
          onClick={onClose}
          aria-label="Đóng"
          className="rounded-lg p-1 text-muted transition-colors hover:bg-surface hover:text-heading cursor-pointer"
        >
          <X className="h-4 w-4" />
        </button>
      </div>

      <div className="min-h-0 flex-1 space-y-5 overflow-auto p-4">
        {loading && <p className="py-10 text-center text-sm text-muted">Đang tải…</p>}
        {error && (
          <p role="alert" className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-sm text-rose-700">
            {error}
          </p>
        )}
        {record && (
          <>
            <ExternalMetaBar
              status={record.response_status}
              queriedAt={record.queried_at}
              lookupKey={record.lookup_key}
              badge={record.initiated_by === 'AI_AGENT' ? 'AI Agent' : 'Chuyên viên'}
              startDate={record.start_date}
              endDate={record.end_date}
              showRaw={showRaw}
              onToggleRaw={() => setShowRaw((v) => !v)}
            />

            {result !== null && result !== undefined ? (
              isCic ? (
                isObj(result) ? <CicBody result={result} /> : null
              ) : (
                <T24Body result={result} />
              )
            ) : (
              <p className="text-sm text-muted">Bản ghi không có dữ liệu phản hồi.</p>
            )}

            {showRaw && (
              <pre className="max-h-96 overflow-auto rounded-xl border border-silver-light bg-surface p-3 font-mono text-[11px] leading-relaxed text-body">
                {JSON.stringify(result, null, 2)}
              </pre>
            )}
          </>
        )}
      </div>
    </div>
  )
}
