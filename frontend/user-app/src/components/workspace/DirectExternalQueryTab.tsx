import { useEffect, useState } from 'react'
import { AlertTriangle, RefreshCw } from 'lucide-react'
import type {
  DirectCicQueryOut,
  DirectT24QueryOut,
  WorkspaceExternalContextOut,
} from '@shared/index'
import { getErrorMessage } from '@/lib/api-client'
import { externalQueryService } from '@/services/external-query.service'
import { CicBody, StatCard, T24Body } from '@/components/investigation/ExternalRecordViewer'

export interface DirectExternalQueryTabProps {
  workspaceId: string
}

type SystemMode = 'CIC' | 'T24'

function WarningBanner({ message }: { message?: string | null }) {
  return (
    <div
      role="alert"
      className="flex items-start gap-2 rounded-md border border-orange-300 bg-orange-50 px-3 py-2 text-sm text-orange-800"
    >
      <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
      <div>
        <p className="font-semibold">Cảnh báo định danh</p>
        <p className="text-xs">
          {message || 'Mã tra cứu không khớp với thông tin doanh nghiệp trong hồ sơ vay.'}
        </p>
      </div>
    </div>
  )
}

function RawJsonToggle({ data }: { data: unknown }) {
  const [show, setShow] = useState(false)
  return (
    <>
      <button
        type="button"
        onClick={() => setShow((v) => !v)}
        className="rounded-md border border-line px-2 py-1 text-xs text-body hover:bg-surface-elevated"
      >
        {show ? 'Ẩn Raw JSON' : 'Xem Raw JSON'}
      </button>
      {show && (
        <pre className="max-h-96 overflow-auto rounded-md border border-line bg-surface-elevated p-2 text-[11px] text-body">
          {JSON.stringify(data, null, 2)}
        </pre>
      )}
    </>
  )
}

function ErrorBox({ message }: { message: string }) {
  return (
    <p role="alert" className="rounded-md border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
      {message}
    </p>
  )
}

const inputCls =
  'w-full rounded-md border border-line bg-surface px-3 py-2 text-sm text-body outline-none focus:border-brand'
const primaryBtn =
  'shrink-0 rounded-md bg-brand px-3 py-2 text-sm font-medium text-white disabled:cursor-not-allowed disabled:opacity-60'

const secondaryBtn =
  'inline-flex shrink-0 items-center gap-1 rounded-md border border-line bg-surface px-3 py-2 text-sm text-body hover:bg-surface-elevated disabled:cursor-not-allowed disabled:opacity-60'

function SourceBadge({ isCached, queriedAt }: { isCached?: boolean; queriedAt: string }) {
  const time = new Date(queriedAt).toLocaleString('vi-VN')
  const cached = isCached === true
  return (
    <p
      className={`rounded-md border px-3 py-1.5 text-xs ${
        cached
          ? 'border-line bg-surface-elevated text-body'
          : 'border-green-300 bg-green-50 text-green-800'
      }`}
    >
      {cached ? '📦 Bản lưu sẵn trong hồ sơ' : '⚡ Dữ liệu mới nhất từ hệ thống'} · Cập nhật lúc: {time}
    </p>
  )
}

export function DirectExternalQueryTab({ workspaceId }: DirectExternalQueryTabProps) {
  const [context, setContext] = useState<WorkspaceExternalContextOut | null>(null)
  const [contextError, setContextError] = useState<string | null>(null)
  const [mode, setMode] = useState<SystemMode>('CIC')

  const [taxCode, setTaxCode] = useState('')
  const [cifCode, setCifCode] = useState('')
  const [startDate, setStartDate] = useState('')
  const [endDate, setEndDate] = useState('')

  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [cicResult, setCicResult] = useState<DirectCicQueryOut | null>(null)
  const [t24Result, setT24Result] = useState<DirectT24QueryOut | null>(null)
  const [showCicRefreshConfirm, setShowCicRefreshConfirm] = useState(false)

  useEffect(() => {
    let cancelled = false
    // Snapshot lỗi không được chặn việc nạp context: coi như chưa có bản lưu sẵn.
    Promise.all([
      externalQueryService.getContext(workspaceId),
      externalQueryService.getLatest(workspaceId).catch(() => null),
    ])
      .then(([ctx, latest]) => {
        if (cancelled) return
        setContext(ctx)
        setContextError(null)
        setTaxCode(ctx.tax_code ?? '')
        setCifCode(ctx.cif_code ?? '')
        setCicResult(latest?.cic ?? null)
        setT24Result(latest?.t24 ?? null)
        setStartDate('')
        setEndDate('')
        setError(null)
        setShowCicRefreshConfirm(false)
      })
      .catch((err: unknown) => {
        if (!cancelled) setContextError(getErrorMessage(err, 'Không tải được thông tin hồ sơ'))
      })
    return () => {
      cancelled = true
    }
  }, [workspaceId])

  const dateInvalid = Boolean(startDate && endDate && endDate < startDate)

  const runCic = async (forceRefresh: boolean) => {
    setShowCicRefreshConfirm(false)
    setLoading(true)
    setError(null)
    try {
      setCicResult(
        await externalQueryService.queryCic(workspaceId, {
          tax_code: taxCode.trim() || null,
          force_refresh: forceRefresh,
        }),
      )
    } catch (err: unknown) {
      setError(getErrorMessage(err, 'Tra cứu CIC thất bại'))
    } finally {
      setLoading(false)
    }
  }

  const runT24 = async (forceRefresh: boolean) => {
    if (dateInvalid) return
    setLoading(true)
    setError(null)
    try {
      setT24Result(
        await externalQueryService.queryT24(workspaceId, {
          cif_code: cifCode.trim() || null,
          start_date: startDate || null,
          end_date: endDate || null,
          force_refresh: forceRefresh,
        }),
      )
    } catch (err: unknown) {
      setError(getErrorMessage(err, 'Tra cứu T24 thất bại'))
    } finally {
      setLoading(false)
    }
  }

  const switchMode = (next: SystemMode) => {
    setMode(next)
    setError(null)
    setShowCicRefreshConfirm(false)
  }

  const taxChanged = context !== null && taxCode.trim() !== (context.tax_code ?? '')
  const cifChanged = context !== null && cifCode.trim() !== (context.cif_code ?? '')

  return (
    <div className="flex h-full min-h-0 flex-col">
      <div className="space-y-3 border-b border-line bg-surface-elevated p-3">
        {context && (
          <p className="truncate text-xs text-muted">
            Hồ sơ: <span className="font-medium text-heading">{context.company_name}</span> · MST {context.tax_code}
            {context.cif_code ? ` · CIF ${context.cif_code}` : ''}
          </p>
        )}
        {contextError && <ErrorBox message={contextError} />}

        <div className="flex gap-1.5" role="group" aria-label="Hệ thống tra cứu">
          {(
            [
              ['CIC', 'Báo cáo CIC (MST)'],
              ['T24', 'Core Banking T24 (CIF)'],
            ] as const
          ).map(([value, label]) => (
            <button
              key={value}
              type="button"
              aria-pressed={mode === value}
              onClick={() => switchMode(value)}
              className={`rounded-full border px-3 py-1 text-xs ${
                mode === value
                  ? 'border-brand bg-brand text-white'
                  : 'border-line bg-surface text-body hover:bg-surface-elevated'
              }`}
            >
              {label}
            </button>
          ))}
        </div>

        {mode === 'CIC' ? (
          <div className="space-y-1.5">
            <div className="flex gap-2">
              <input
                value={taxCode}
                onChange={(e) => setTaxCode(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === 'Enter' && !loading) void runCic(false)
                }}
                placeholder="Mã số thuế"
                aria-label="Mã số thuế"
                className={inputCls}
              />
              <button
                type="button"
                disabled={loading || !taxCode.trim()}
                onClick={() => void runCic(false)}
                className={primaryBtn}
              >
                {loading ? 'Đang tra…' : 'Tra cứu'}
              </button>
              <button
                type="button"
                disabled={loading || !taxCode.trim()}
                onClick={() => setShowCicRefreshConfirm(true)}
                className={secondaryBtn}
              >
                <RefreshCw className="h-3.5 w-3.5" />
                Lấy dữ liệu mới nhất
              </button>
            </div>
            {showCicRefreshConfirm && (
              <div
                role="alertdialog"
                aria-label="Xác nhận tra cứu mới từ CIC"
                className="space-y-2 rounded-md border border-amber-300 bg-amber-50 px-3 py-2 text-amber-900"
              >
                <p className="text-sm font-semibold">Xác nhận tra cứu mới từ CIC</p>
                <p className="text-xs">
                  Truy vấn trực tiếp hệ thống CIC sẽ phát sinh phí tra cứu mới. Bạn có chắc chắn muốn cập nhật?
                </p>
                <div className="flex justify-end gap-2">
                  <button
                    type="button"
                    onClick={() => setShowCicRefreshConfirm(false)}
                    className="rounded-md border border-amber-300 bg-white px-3 py-1 text-xs text-amber-900 hover:bg-amber-100"
                  >
                    Hủy
                  </button>
                  <button
                    type="button"
                    disabled={loading}
                    onClick={() => void runCic(true)}
                    className="rounded-md bg-amber-600 px-3 py-1 text-xs font-medium text-white hover:bg-amber-700 disabled:opacity-60"
                  >
                    Xác nhận cập nhật
                  </button>
                </div>
              </div>
            )}
            {taxChanged && context && (
              <button
                type="button"
                onClick={() => setTaxCode(context.tax_code ?? '')}
                className="text-xs text-brand underline"
              >
                Khôi phục MST hồ sơ
              </button>
            )}
          </div>
        ) : (
          <div className="space-y-1.5">
            <div className="flex gap-2">
              <input
                value={cifCode}
                onChange={(e) => setCifCode(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === 'Enter' && !loading) void runT24(false)
                }}
                placeholder="Mã CIF"
                aria-label="Mã CIF"
                className={inputCls}
              />
              <button
                type="button"
                disabled={loading || dateInvalid || !cifCode.trim()}
                onClick={() => void runT24(false)}
                className={primaryBtn}
              >
                {loading ? 'Đang tra…' : 'Tra cứu / Lọc'}
              </button>
              <button
                type="button"
                disabled={loading || dateInvalid || !cifCode.trim()}
                onClick={() => void runT24(true)}
                className={secondaryBtn}
              >
                <RefreshCw className="h-3.5 w-3.5" />
                Lấy dữ liệu mới nhất
              </button>
            </div>
            {cifChanged && context?.cif_code && (
              <button
                type="button"
                onClick={() => setCifCode(context.cif_code ?? '')}
                className="text-xs text-brand underline"
              >
                Khôi phục CIF hồ sơ
              </button>
            )}
            <div className="grid grid-cols-2 gap-2">
              <label className="text-[11px] text-muted">
                Từ ngày
                <input
                  type="date"
                  value={startDate}
                  onChange={(e) => setStartDate(e.target.value)}
                  className={inputCls}
                />
              </label>
              <label className="text-[11px] text-muted">
                Đến ngày
                <input
                  type="date"
                  value={endDate}
                  min={startDate || undefined}
                  onChange={(e) => setEndDate(e.target.value)}
                  className={inputCls}
                />
              </label>
            </div>
            {dateInvalid && (
              <p className="text-xs text-red-600">Ngày kết thúc phải lớn hơn hoặc bằng ngày bắt đầu.</p>
            )}
          </div>
        )}
      </div>

      <div className="min-h-0 flex-1 space-y-3 overflow-auto p-3">
        {error && <ErrorBox message={error} />}

        {mode === 'CIC' && cicResult && (
          <>
            <SourceBadge isCached={cicResult.is_cached} queriedAt={cicResult.queried_at} />
            {cicResult.identity_mismatch_warning && <WarningBanner message={cicResult.warning_message} />}
            <div className="grid grid-cols-2 gap-2">
              <StatCard label="Mã tra cứu" value={cicResult.lookup_key} />
              <StatCard label="Thời điểm" value={new Date(cicResult.queried_at).toLocaleString('vi-VN')} />
              <StatCard label="Trạng thái" value={cicResult.response_status} />
            </div>
            {cicResult.report ? (
              <CicBody result={cicResult.report} />
            ) : (
              <p className="text-sm text-muted">Không có dữ liệu báo cáo CIC.</p>
            )}
            <RawJsonToggle data={cicResult.report} />
          </>
        )}

        {mode === 'T24' && t24Result && (
          <>
            <SourceBadge isCached={t24Result.is_cached} queriedAt={t24Result.queried_at} />
            {t24Result.identity_mismatch_warning && <WarningBanner message={t24Result.warning_message} />}
            <div className="grid grid-cols-2 gap-2">
              <StatCard label="Mã CIF tra cứu" value={t24Result.lookup_key} />
              <StatCard label="Thời điểm" value={new Date(t24Result.queried_at).toLocaleString('vi-VN')} />
              <StatCard label="Trạng thái" value={t24Result.response_status} />
              {(t24Result.start_date || t24Result.end_date) && (
                <StatCard
                  label="Khoảng ngày"
                  value={`${t24Result.start_date ?? '—'} → ${t24Result.end_date ?? '—'}`}
                />
              )}
            </div>
            <T24Body result={{ summary: t24Result.summary, accounts: t24Result.accounts }} />
            <RawJsonToggle data={{ summary: t24Result.summary, accounts: t24Result.accounts }} />
          </>
        )}

        {!error && ((mode === 'CIC' && !cicResult) || (mode === 'T24' && !t24Result)) && (
          <p className="py-10 text-center text-sm text-muted">
            Hồ sơ chưa có dữ liệu {mode === 'CIC' ? 'CIC' : 'Core Banking T24'} lưu sẵn. Nhập mã và bấm “Tra cứu” hoặc
            “Lấy dữ liệu mới nhất” để lấy dữ liệu.
          </p>
        )}
      </div>
    </div>
  )
}
