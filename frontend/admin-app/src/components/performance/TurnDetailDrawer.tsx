/**
 * TurnDetailDrawer — Drawer chi tiết số đo của một lượt hỏi.
 * Gồm: mốc TTFT / First text / Last text, phân rã Thinking / Sinh text / Tool, trạng thái, feedback,
 * link sang Nhật ký kiểm toán (lọc run_id) và Langfuse.
 */
import { useEffect } from 'react'
import { Link } from 'react-router'
import { ExternalLink, X } from 'lucide-react'
import { performanceService } from '@/services/performanceService'
import { useFetch } from '@/pages/performance/useFetch'
import { Badge } from '@/components/ui/primitives'
import { FetchError, LoadingBlock } from './ui'
import { REASON_LABELS, STATUS_LABELS, TERMINATION_LABELS, formatDateTime, formatMs } from './format'

interface Props {
  turnId: string
  onClose: () => void
}

/** Trang audit chỉ giữ `run_id` khi URL có `since`; lùi 1 ngày để chắc chắn bao trùm lượt hỏi. */
function auditLinkForRun(runId: string, createdAt: string): string {
  const d = new Date(createdAt)
  d.setDate(d.getDate() - 1)
  const since = `${d.toISOString().slice(0, 10)}T00:00:00`
  return `/audit?run_id=${runId}&since=${encodeURIComponent(since)}`
}

function Row({ label, value }: { label: string; value: React.ReactNode }) {
  return (
    <div className="flex items-baseline justify-between gap-4 py-1.5 border-b border-line last:border-0 text-sm">
      <span className="text-muted">{label}</span>
      <span className="text-heading font-medium text-right tabular-nums">{value}</span>
    </div>
  )
}

export function TurnDetailDrawer({ turnId, onClose }: Props) {
  const { data: t, loading, error } = useFetch(() => performanceService.getTurn(turnId), turnId)

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && onClose()
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [onClose])

  return (
    <div className="fixed inset-0 z-50 flex justify-end bg-black/40" onClick={(e) => e.target === e.currentTarget && onClose()}>
      <aside className="w-full max-w-lg h-full bg-surface-elevated border-l border-line shadow-xl overflow-y-auto">
        <header className="sticky top-0 bg-surface-elevated border-b border-line px-5 py-4 flex items-center justify-between">
          <h2 className="text-base font-semibold font-heading text-heading">Chi tiết lượt hỏi</h2>
          <button type="button" onClick={onClose} aria-label="Đóng" className="p-1 rounded hover:bg-surface cursor-pointer">
            <X className="w-5 h-5 text-muted" />
          </button>
        </header>

        <div className="p-5 space-y-5">
          <FetchError message={error} />
          {loading && !t ? (
            <LoadingBlock height={200} />
          ) : t ? (
            <>
              <section className="space-y-2">
                <div className="flex flex-wrap items-center gap-2">
                  <Badge variant={t.status === 'FAILED' ? 'red' : t.status === 'COMPLETED' ? 'emerald' : 'zinc'}>
                    {STATUS_LABELS[t.status] ?? t.status}
                  </Badge>
                  {t.termination_reason && (
                    <Badge variant="zinc">{TERMINATION_LABELS[t.termination_reason] ?? t.termination_reason}</Badge>
                  )}
                  <Badge variant="zinc">{t.origin === 'APPRAISAL' ? 'Trang thẩm định' : 'Chat'}</Badge>
                  <span className="text-xs text-muted">{formatDateTime(t.created_at)}</span>
                </div>
                <p className="text-sm text-body whitespace-pre-wrap">&ldquo;{t.user_query}&rdquo;</p>
              </section>

              <section>
                <h3 className="text-xs font-semibold text-muted uppercase tracking-wide mb-1">Mốc thời gian</h3>
                <Row label="TTFT (first token)" value={formatMs(t.ttft_ms)} />
                <Row label="First text" value={formatMs(t.first_text_ms)} />
                <Row label="Last text" value={formatMs(t.last_text_ms)} />
                <Row label="Tổng thời gian" value={<strong>{formatMs(t.total_ms)}</strong>} />
              </section>

              <section>
                <h3 className="text-xs font-semibold text-muted uppercase tracking-wide mb-1">Phân rã</h3>
                <Row label="Thinking" value={formatMs(t.thinking_ms)} />
                <Row label="Sinh text" value={formatMs(t.generating_ms)} />
                <Row label={`Tool (${t.tool_calls} lần gọi)`} value={formatMs(t.tool_ms)} />
                <Row label="Lần gọi LLM" value={t.llm_calls} />
                <Row label="Số bước điều tra" value={t.steps ?? '—'} />
                <Row label="Model" value={t.model_name ?? '—'} />
              </section>

              <section>
                <h3 className="text-xs font-semibold text-muted uppercase tracking-wide mb-1">Mã truy vết</h3>
                <Row label="turn_id" value={<code className="text-xs">{t.turn_id}</code>} />
                <Row label="run_id" value={<code className="text-xs">{t.run_id ?? '—'}</code>} />
              </section>

              {t.feedbacks.length > 0 && (
                <section className="space-y-2">
                  <h3 className="text-xs font-semibold text-muted uppercase tracking-wide">Phản hồi của chuyên viên</h3>
                  {t.feedbacks.map((fb) => (
                    <div key={`${fb.username}-${fb.created_at}`} className="rounded-lg border border-line bg-page p-3 text-sm space-y-1">
                      <div className="flex items-center justify-between">
                        <span className="font-semibold text-heading">{fb.username}</span>
                        <Badge variant={fb.rating === 'BAD' ? 'red' : 'emerald'}>{fb.rating === 'BAD' ? 'Chưa tốt' : 'Tốt'}</Badge>
                      </div>
                      {fb.reasons.length > 0 && (
                        <p className="text-xs text-body">{fb.reasons.map((r) => REASON_LABELS[r] ?? r).join(' · ')}</p>
                      )}
                      {fb.comment && <p className="text-xs text-muted italic">{fb.comment}</p>}
                    </div>
                  ))}
                </section>
              )}

              <section className="flex flex-wrap gap-3 pt-1 text-sm">
                {t.run_id && (
                  <Link to={auditLinkForRun(t.run_id, t.created_at)} className="inline-flex items-center gap-1 text-brand font-medium hover:underline">
                    Xem trong Nhật ký kiểm toán
                  </Link>
                )}
                {t.langfuse_url && (
                  <a href={t.langfuse_url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 text-brand font-medium hover:underline">
                    <ExternalLink className="w-4 h-4" /> Mở Langfuse
                  </a>
                )}
              </section>
            </>
          ) : null}
        </div>
      </aside>
    </div>
  )
}
