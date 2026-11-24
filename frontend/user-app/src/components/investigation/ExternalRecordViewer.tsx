import { useEffect, useState, type ReactNode } from 'react'
import { ArrowLeft, X } from 'lucide-react'
import type { ExternalQueryRecordDetailOut } from '@shared/index'
import { getErrorMessage } from '@/lib/api-client'
import { externalQueryService } from '@/services/external-query.service'

export interface ExternalRecordViewerProps {
  workspaceId: string
  recordId: string
  onBackToSearch: () => void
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

export function StatCard({ label, value }: { label: string; value: ReactNode }) {
  return (
    <div className="rounded-md border border-line bg-surface-elevated px-3 py-2">
      <p className="text-[11px] text-muted">{label}</p>
      <p className="text-sm font-semibold text-heading">{value}</p>
    </div>
  )
}

function Table({ title, columns, rows }: { title: string; columns: [string, string][]; rows: Obj[] }) {
  if (rows.length === 0) return null
  return (
    <section>
      <h4 className="mb-1 text-xs font-semibold text-heading">{title}</h4>
      <div className="overflow-auto rounded-md border border-line bg-surface-elevated">
        <table className="w-full text-xs">
          <thead className="bg-surface text-left text-muted">
            <tr>
              {columns.map(([, label]) => (
                <th key={label} className="px-2 py-1 font-medium">
                  {label}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((row, i) => (
              <tr key={i} className="border-t border-line">
                {columns.map(([key]) => (
                  <td key={key} className="px-2 py-1 text-body">
                    {key === 'amount' || key === 'balance' || key.endsWith('_amount') ? money(row[key]) : text(row[key])}
                  </td>
                ))}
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
    <div className="space-y-3">
      <div className="grid grid-cols-2 gap-2">
        <StatCard label="Điểm tín dụng" value={text(pick(result, 'credit_score', 'score'))} />
        <StatCard label="Hạng tín nhiệm" value={text(pick(result, 'rating', 'credit_rating'))} />
        <StatCard label="Nhóm nợ hiện tại" value={text(pick(result, 'risk_group', 'debt_group'))} />
        <StatCard label="Tổng dư nợ" value={money(total)} />
      </div>
      <Table
        title="Dư nợ tại từng TCTD"
        columns={[
          ['lender', 'TCTD'],
          ['balance', 'Dư nợ'],
          ['group', 'Nhóm nợ'],
        ]}
        rows={debts}
      />
      <Table
        title="Nghĩa vụ ngoại bảng (L/C, bảo lãnh)"
        columns={[
          ['type', 'Loại'],
          ['lender', 'TCTD'],
          ['amount', 'Giá trị'],
        ]}
        rows={offBalance}
      />
      <Table
        title="Lịch sử tra cứu"
        columns={[
          ['date', 'Ngày'],
          ['institution', 'Đơn vị tra cứu'],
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
    <div className="space-y-3">
      <div className="grid grid-cols-2 gap-2">
        <StatCard label="Tổng số dư CASA" value={money(totalBalance)} />
        <StatCard label="Doanh số ghi Có 12 tháng" value={money(pick(summary, 'credit_turnover_12m'))} />
        <StatCard label="Số ngày quá hạn" value={text(pick(summary, 'overdue_days'))} />
        <StatCard label="Số tài khoản" value={accounts.length} />
      </div>
      <Table
        title="Tài khoản / Hạn mức & dư nợ nội bộ"
        columns={[
          ['account_no', 'Số tài khoản'],
          ['currency', 'Tiền tệ'],
          ['balance', 'Số dư'],
        ]}
        rows={accounts}
      />
      <Table
        title="Danh mục TSBĐ"
        columns={[
          ['description', 'Tài sản'],
          ['value', 'Giá trị'],
        ]}
        rows={collaterals}
      />
      <Table
        title="Sao kê giao dịch"
        columns={[
          ['date', 'Ngày'],
          ['direction', 'CREDIT/DEBIT'],
          ['amount', 'Số tiền'],
          ['description', 'Diễn giải'],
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
    <div className="flex h-full min-h-0 flex-col bg-surface">
      <div className="flex items-center gap-2 border-b border-line bg-surface-elevated px-3 py-2">
        <button
          type="button"
          onClick={onBackToSearch}
          className="inline-flex items-center gap-1 rounded-md border border-line px-2 py-1 text-xs text-body hover:bg-surface"
        >
          <ArrowLeft className="h-3.5 w-3.5" /> Tra cứu nguồn
        </button>
        <p className="flex-1 truncate text-sm font-semibold text-heading">
          {record ? `${record.system_name} (${record.system_code})` : 'Bản ghi hệ thống ngoài'}
        </p>
        <button
          type="button"
          onClick={onClose}
          aria-label="Đóng"
          className="rounded-md p-1 text-muted hover:bg-surface hover:text-heading"
        >
          <X className="h-4 w-4" />
        </button>
      </div>

      <div className="min-h-0 flex-1 space-y-3 overflow-auto p-3">
        {loading && <p className="py-10 text-center text-sm text-muted">Đang tải…</p>}
        {error && (
          <p role="alert" className="rounded-md border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
            {error}
          </p>
        )}
        {record && (
          <>
            <div className="grid grid-cols-2 gap-2">
              <StatCard label="Hệ thống" value={record.system_code} />
              <StatCard label="Mã tra cứu" value={record.lookup_key} />
              <StatCard label="Thời điểm truy vấn" value={new Date(record.queried_at).toLocaleString('vi-VN')} />
              <StatCard label="Trạng thái" value={text(record.response_status)} />
              <StatCard
                label="Nguồn gọi"
                value={record.initiated_by === 'AI_AGENT' ? 'AI Agent' : 'Chuyên viên'}
              />
              {(record.start_date || record.end_date) && (
                <StatCard label="Khoảng ngày" value={`${text(record.start_date)} → ${text(record.end_date)}`} />
              )}
            </div>

            {result !== null && result !== undefined ? (
              isCic ? (
                isObj(result) ? <CicBody result={result} /> : null
              ) : (
                <T24Body result={result} />
              )
            ) : (
              <p className="text-sm text-muted">Bản ghi không có dữ liệu phản hồi.</p>
            )}

            <button
              type="button"
              onClick={() => setShowRaw((v) => !v)}
              className="rounded-md border border-line px-2 py-1 text-xs text-body hover:bg-surface-elevated"
            >
              {showRaw ? 'Ẩn Raw JSON Payload' : 'Xem Raw JSON Payload'}
            </button>
            {showRaw && (
              <pre className="max-h-96 overflow-auto rounded-md border border-line bg-surface-elevated p-2 text-[11px] text-body">
                {JSON.stringify(result, null, 2)}
              </pre>
            )}
          </>
        )}
      </div>
    </div>
  )
}
