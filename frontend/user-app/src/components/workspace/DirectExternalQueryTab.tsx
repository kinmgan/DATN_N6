import { useEffect, useState } from 'react'
import { AlertTriangle, Database, RefreshCw, RotateCcw, Search } from 'lucide-react'
import type {
  DirectCicQueryOut,
  DirectT24QueryOut,
  WorkspaceExternalContextOut,
} from '@shared/index'
import { getErrorMessage } from '@/lib/api-client'
import { externalQueryService } from '@/services/external-query.service'
import { CicBody, ExternalMetaBar, T24Body } from '@/components/investigation/ExternalRecordViewer'

export interface DirectExternalQueryTabProps {
  workspaceId: string
}

type SystemMode = 'CIC' | 'T24'

function WarningBanner({ message }: { message?: string | null }) {
  return (
    <div
      role="alert"
      className="flex items-start gap-2.5 rounded-xl border border-amber-200 bg-amber-50/80 px-3.5 py-2.5 text-sm text-amber-900"
    >
      <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" />
      <div className="space-y-0.5">
        <p className="text-xs font-semibold">Cảnh báo định danh</p>
        <p className="text-xs text-amber-800">
          {message || 'Mã tra cứu không khớp với thông tin doanh nghiệp trong hồ sơ vay.'}
        </p>
      </div>
    </div>
  )
}

function ErrorBox({ message }: { message: string }) {
  return (
    <p
      role="alert"
      className="rounded-xl border border-rose-200 bg-rose-50/80 px-3.5 py-2.5 text-xs font-medium text-rose-700"
    >
      {message}
    </p>
  )
}

const inputCls =
  'h-9 w-full rounded-lg border border-silver-light bg-surface-elevated px-3 text-sm text-heading placeholder:text-muted outline-none transition-colors focus:border-brand focus:bg-surface-elevated'

const primaryBtn =
  'inline-flex h-9 shrink-0 items-center justify-center rounded-lg bg-brand px-4 text-xs font-medium text-brand-foreground transition-colors hover:bg-brand-hover disabled:cursor-not-allowed disabled:opacity-50'

const secondaryBtn =
  'inline-flex h-9 shrink-0 items-center justify-center gap-1.5 rounded-lg border border-silver-light bg-surface-elevated px-3 text-xs font-medium text-body transition-colors hover:bg-surface hover:text-heading disabled:cursor-not-allowed disabled:opacity-50'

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
  const [showRaw, setShowRaw] = useState(false)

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
        setShowRaw(false)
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
    setShowRaw(false)
  }

  const taxChanged = context !== null && taxCode.trim() !== (context.tax_code ?? '')
  const cifChanged = context !== null && cifCode.trim() !== (context.cif_code ?? '')

  return (
    <div className="@container flex h-full min-h-0 flex-col bg-surface-elevated">
      {/* Header & Controls */}
      <div className="space-y-3 border-b border-silver-light bg-surface-elevated px-4 py-3.5 @3xl:px-5 @3xl:py-4">
        <div className="flex flex-col gap-2.5 @3xl:flex-row @3xl:items-center @3xl:justify-between">
          {context ? (
            <div className="min-w-0">
              <p className="truncate text-sm font-semibold text-heading">{context.company_name}</p>
              <p className="mt-0.5 truncate text-xs text-muted">
                MST <span className="font-mono text-body">{context.tax_code}</span>
                {context.cif_code && (
                  <>
                    <span className="mx-1.5 text-silver">·</span>
                    CIF <span className="font-mono text-body">{context.cif_code}</span>
                  </>
                )}
              </p>
            </div>
          ) : (
            <div />
          )}

          {/* Segmented control */}
          <div
            className="grid w-full shrink-0 grid-cols-2 rounded-lg bg-surface p-0.5 @3xl:inline-flex @3xl:w-auto"
            role="group"
            aria-label="Hệ thống tra cứu"
          >
            {(
              [
                ['CIC', 'Báo cáo CIC (MST)'],
                ['T24', 'Core Banking T24 (CIF)'],
              ] as const
            ).map(([value, label]) => {
              const active = mode === value
              return (
                <button
                  key={value}
                  type="button"
                  aria-pressed={active}
                  onClick={() => switchMode(value)}
                  className={`truncate rounded-md px-3 py-1.5 text-xs font-medium transition-all ${
                    active
                      ? 'bg-surface-elevated text-heading shadow-xs'
                      : 'text-muted hover:text-heading'
                  }`}
                >
                  {label}
                </button>
              )
            })}
          </div>
        </div>

        {contextError && <ErrorBox message={contextError} />}

        {mode === 'CIC' ? (
          <div className="space-y-2">
            <div className="flex flex-wrap items-center gap-2">
              <div className="relative min-w-[180px] flex-1">
                <Search className="pointer-events-none absolute top-1/2 left-3 h-3.5 w-3.5 -translate-y-1/2 text-muted" />
                <input
                  value={taxCode}
                  onChange={(e) => setTaxCode(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === 'Enter' && !loading) void runCic(false)
                  }}
                  placeholder="Nhập mã số thuế…"
                  aria-label="Mã số thuế"
                  className={`${inputCls} pl-8 font-mono`}
                />
              </div>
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
                title="Lấy dữ liệu mới nhất trực tiếp từ CIC"
                className={secondaryBtn}
              >
                <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
                <span>Làm mới</span>
              </button>
            </div>

            {showCicRefreshConfirm && (
              <div
                role="alertdialog"
                aria-label="Xác nhận tra cứu mới từ CIC"
                className="flex flex-col gap-2.5 rounded-xl border border-amber-200 bg-amber-50/80 px-3.5 py-3 text-amber-900 @md:flex-row @md:items-center @md:justify-between"
              >
                <div className="space-y-0.5">
                  <p className="text-xs font-semibold">Xác nhận tra cứu mới từ CIC</p>
                  <p className="text-xs text-amber-800">
                    Truy vấn trực tiếp hệ thống CIC sẽ phát sinh phí tra cứu mới. Bạn có chắc chắn muốn cập nhật?
                  </p>
                </div>
                <div className="flex shrink-0 justify-end gap-2">
                  <button
                    type="button"
                    onClick={() => setShowCicRefreshConfirm(false)}
                    className="rounded-lg border border-amber-300 bg-surface-elevated px-3 py-1.5 text-xs font-medium text-amber-900 transition-colors hover:bg-amber-100"
                  >
                    Hủy
                  </button>
                  <button
                    type="button"
                    disabled={loading}
                    onClick={() => void runCic(true)}
                    className="rounded-lg bg-amber-600 px-3 py-1.5 text-xs font-medium text-white transition-colors hover:bg-amber-700 disabled:opacity-60"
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
                className="inline-flex items-center gap-1 text-xs font-medium text-muted transition-colors hover:text-heading"
              >
                <RotateCcw className="h-3 w-3" />
                Khôi phục MST hồ sơ ({context.tax_code})
              </button>
            )}
          </div>
        ) : (
          <div className="space-y-2">
            <div className="flex flex-col gap-2 @3xl:flex-row @3xl:items-center">
              <div className="flex min-w-0 flex-1 items-center gap-2 @3xl:contents">
                <div className="relative min-w-0 flex-1 @3xl:order-1">
                  <Search className="pointer-events-none absolute top-1/2 left-3 h-3.5 w-3.5 -translate-y-1/2 text-muted" />
                  <input
                    value={cifCode}
                    onChange={(e) => setCifCode(e.target.value)}
                    onKeyDown={(e) => {
                      if (e.key === 'Enter' && !loading) void runT24(false)
                    }}
                    placeholder="Nhập mã CIF…"
                    aria-label="Mã CIF"
                    className={`${inputCls} pl-8 font-mono`}
                  />
                </div>

                <div className="flex shrink-0 items-center gap-2 @3xl:order-3">
                  <button
                    type="button"
                    disabled={loading || dateInvalid || !cifCode.trim()}
                    onClick={() => void runT24(false)}
                    className={primaryBtn}
                  >
                    {loading ? 'Đang tra…' : 'Tra cứu'}
                  </button>
                  <button
                    type="button"
                    disabled={loading || dateInvalid || !cifCode.trim()}
                    onClick={() => void runT24(true)}
                    title="Lấy dữ liệu mới nhất trực tiếp từ Core Banking T24"
                    className={secondaryBtn}
                  >
                    <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
                    <span>Làm mới</span>
                  </button>
                </div>
              </div>

              <div className="flex h-9 items-center gap-2 rounded-lg border border-silver-light bg-surface-elevated px-2.5 text-xs text-muted @3xl:order-2 @3xl:shrink-0">
                <span className="shrink-0 text-[11px] text-muted @3xl:hidden">Khoảng ngày</span>
                <input
                  type="date"
                  aria-label="Từ ngày"
                  value={startDate}
                  onChange={(e) => setStartDate(e.target.value)}
                  className="min-w-0 flex-1 bg-transparent text-xs tabular-nums text-heading outline-none @3xl:flex-none"
                />
                <span aria-hidden="true" className="shrink-0 text-silver">
                  →
                </span>
                <input
                  type="date"
                  aria-label="Đến ngày"
                  value={endDate}
                  min={startDate || undefined}
                  onChange={(e) => setEndDate(e.target.value)}
                  className="min-w-0 flex-1 bg-transparent text-xs tabular-nums text-heading outline-none @3xl:flex-none"
                />
              </div>
            </div>

            {cifChanged && context?.cif_code && (
              <button
                type="button"
                onClick={() => setCifCode(context.cif_code ?? '')}
                className="inline-flex items-center gap-1 text-xs font-medium text-muted transition-colors hover:text-heading"
              >
                <RotateCcw className="h-3 w-3" />
                Khôi phục CIF hồ sơ ({context.cif_code})
              </button>
            )}
            {dateInvalid && (
              <p className="text-xs text-rose-600">Ngày kết thúc phải lớn hơn hoặc bằng ngày bắt đầu.</p>
            )}
          </div>
        )}
      </div>

      {/* Results Body */}
      <div className="min-h-0 flex-1 space-y-5 overflow-auto px-4 py-4 @3xl:px-5">
        {error && <ErrorBox message={error} />}

        {mode === 'CIC' && cicResult && (
          <>
            <ExternalMetaBar
              status={cicResult.response_status}
              queriedAt={cicResult.queried_at}
              lookupLabel="MST"
              lookupKey={cicResult.lookup_key}
              sourceLabel={{
                text: cicResult.is_cached ? 'Bản lưu sẵn' : 'Dữ liệu mới nhất',
                fresh: !cicResult.is_cached,
              }}
              showRaw={showRaw}
              onToggleRaw={() => setShowRaw((v) => !v)}
            />
            {cicResult.identity_mismatch_warning && <WarningBanner message={cicResult.warning_message} />}
            {cicResult.report ? (
              <CicBody result={cicResult.report} />
            ) : (
              <p className="text-sm text-muted">Không có dữ liệu báo cáo CIC.</p>
            )}
            {showRaw && (
              <pre className="max-h-96 overflow-auto rounded-xl border border-silver-light bg-surface p-3 font-mono text-[11px] leading-relaxed text-body">
                {JSON.stringify(cicResult.report, null, 2)}
              </pre>
            )}
          </>
        )}

        {mode === 'T24' && t24Result && (
          <>
            <ExternalMetaBar
              status={t24Result.response_status}
              queriedAt={t24Result.queried_at}
              lookupLabel="CIF"
              lookupKey={t24Result.lookup_key}
              sourceLabel={{
                text: t24Result.is_cached ? 'Bản lưu sẵn' : 'Dữ liệu mới nhất',
                fresh: !t24Result.is_cached,
              }}
              startDate={t24Result.start_date}
              endDate={t24Result.end_date}
              showRaw={showRaw}
              onToggleRaw={() => setShowRaw((v) => !v)}
            />
            {t24Result.identity_mismatch_warning && <WarningBanner message={t24Result.warning_message} />}
            <T24Body result={{ summary: t24Result.summary, accounts: t24Result.accounts }} />
            {showRaw && (
              <pre className="max-h-96 overflow-auto rounded-xl border border-silver-light bg-surface p-3 font-mono text-[11px] leading-relaxed text-body">
                {JSON.stringify({ summary: t24Result.summary, accounts: t24Result.accounts }, null, 2)}
              </pre>
            )}
          </>
        )}

        {!error && ((mode === 'CIC' && !cicResult) || (mode === 'T24' && !t24Result)) && (
          <div className="flex flex-col items-center justify-center py-14 text-center">
            <div className="mb-3 flex h-10 w-10 items-center justify-center rounded-full bg-surface text-muted">
              <Database className="h-4 w-4" />
            </div>
            <p className="text-sm font-medium text-heading">
              Chưa có dữ liệu {mode === 'CIC' ? 'CIC' : 'Core Banking T24'}
            </p>
            <p className="mt-1 max-w-sm text-xs text-muted">
              Nhập mã và bấm “Tra cứu” hoặc “Làm mới” để lấy dữ liệu từ hệ thống.
            </p>
          </div>
        )}
      </div>
    </div>
  )
}
