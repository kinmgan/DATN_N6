import type { AppraisalCell, EnrichedCitationOut } from '@shared/index'
import { AlertTriangle, ExternalLink, Info } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { CELL_FLAG_TEXT, formatDateTime } from './appraisalUtils'

interface CellValueProps {
  cell: AppraisalCell | undefined
  onSelectCitation: (citation: EnrichedCitationOut) => void
}

/** Một ô giá trị: bấm để xem nguồn (evidence, hệ thống nguồn hoặc cách tính) */
export function CellValue({ cell, onSelectCitation }: CellValueProps) {
  const [open, setOpen] = useState(false)
  const ref = useRef<HTMLDivElement | null>(null)
  const [pos, setPos] = useState<{ top: number; left: number } | null>(null)

  useEffect(() => {
    if (!open) return
    function onDown(event: MouseEvent) {
      if (ref.current && !ref.current.contains(event.target as globalThis.Node)) setOpen(false)
    }
    const close = () => setOpen(false)
    document.addEventListener('mousedown', onDown)
    window.addEventListener('scroll', close, true)
    return () => {
      document.removeEventListener('mousedown', onDown)
      window.removeEventListener('scroll', close, true)
    }
  }, [open])

  if (!cell) {
    return (
      <span className="text-slate-300 select-none text-sm" title="Chưa có giá trị">
        —
      </span>
    )
  }

  const flags = Array.from(new Set(cell.flags.map((f) => CELL_FLAG_TEXT[f]).filter(Boolean)))
  const isCrossCheckMismatch = cell.flags.includes('CROSS_CHECK_MISMATCH')
  const isCrossCheckWarning = !isCrossCheckMismatch && cell.flags.includes('CROSS_CHECK_WARNING')
  const failedFormula = cell.formula?.reason
  const empty = cell.display === null || cell.display === ''
  const hasDetail = Boolean(cell.evidence || cell.system_source || cell.formula)

  const valueColorClass = empty
    ? 'text-slate-400 italic text-xs'
    : isCrossCheckMismatch
      ? 'text-red-700 font-semibold'
      : isCrossCheckWarning
        ? 'text-amber-700 font-semibold'
        : 'text-slate-900 font-medium'

  return (
    <div ref={ref} className="relative inline-block max-w-full">
      <button
        type="button"
        onClick={(event) => {
          if (!hasDetail) return
          // Popover dùng vị trí cố định để không bị bảng cuộn ngang cắt mất
          const rect = event.currentTarget.getBoundingClientRect()
          setPos({ top: rect.bottom + 4, left: Math.max(8, Math.min(rect.left, window.innerWidth - 336)) })
          setOpen((o) => !o)
        }}
        className={`inline-flex items-center gap-1 text-left tabular-nums ${
          hasDetail ? 'cursor-pointer hover:underline decoration-dotted underline-offset-4' : 'cursor-default'
        } ${valueColorClass}`}
        title={failedFormula ?? cell.formula?.detail ?? (flags.join('; ') || undefined)}
      >
        {failedFormula ? (
          <span className="text-xs text-muted italic">Không tính được</span>
        ) : empty ? (
          'Không có'
        ) : (
          cell.display
        )}
        {flags.length > 0 && (
          <AlertTriangle
            className={`w-3.5 h-3.5 shrink-0 appraisal-noprint ${
              isCrossCheckMismatch ? 'text-red-600' : 'text-amber-600'
            }`}
            aria-label={flags.join('; ')}
          />
        )}
      </button>

      {open && pos && (
        <div
          style={{ position: 'fixed', top: pos.top, left: pos.left }}
          className="z-30 w-80 max-h-[60vh] overflow-y-auto rounded-xl border border-line bg-surface-elevated shadow-lg p-3 text-xs space-y-2 text-left appraisal-noprint">
          {flags.map((f) => (
            <p
              key={f}
              className={`flex items-start gap-1.5 ${isCrossCheckMismatch ? 'text-red-700 font-medium' : 'text-amber-700'}`}
            >
              <AlertTriangle className="w-3.5 h-3.5 mt-0.5 shrink-0" />
              {f}
            </p>
          ))}
          {cell.system_source && (
            <p className="text-body">
              Nguồn: <strong>{cell.system_source.group}</strong> · {cell.system_source.source_key} · lúc{' '}
              {formatDateTime(cell.system_source.at)}
            </p>
          )}
          {cell.formula && (
            <div className="space-y-1 text-body">
              <p className="font-medium text-heading">{cell.formula.expression}</p>
              {cell.formula.detail && (
                <p className="rounded-lg bg-surface border border-line/70 p-2 text-heading font-medium">
                  {cell.formula.detail}
                </p>
              )}
              {cell.formula.reason ? (
                <p className="text-amber-700">{cell.formula.reason}</p>
              ) : !cell.formula.detail ? (
                <p className="flex items-center gap-1 text-muted">
                  <Info className="w-3 h-3" /> Tính từ số cuối kỳ của các field gốc trong hồ sơ.
                </p>
              ) : null}
            </div>
          )}
          {cell.evidence && (
            <div className="space-y-2">
              <p className="text-body">{cell.evidence.extracted_content}</p>
              {cell.evidence.citations.map((c) => (
                <div key={c.citation_id} className="rounded-lg bg-surface border border-line/70 p-2 space-y-1">
                  <p className="font-medium text-heading">
                    {c.source_type === 'EXTERNAL_RECORD'
                      ? (c.system_name ?? c.system_code ?? 'Hệ thống ngoài')
                      : (c.doc_title ?? 'Tài liệu')}
                    {c.page_number ? ` · tr. ${c.page_number}` : ''}
                  </p>
                  <p className="text-muted italic line-clamp-4">“{c.quote_snippet}”</p>
                  <button
                    type="button"
                    onClick={() => onSelectCitation(c)}
                    className="inline-flex items-center gap-1 text-accent hover:underline cursor-pointer"
                  >
                    <ExternalLink className="w-3 h-3" /> Mở nguồn
                  </button>
                </div>
              ))}
              {cell.evidence.citations.length === 0 && (
                <p className="text-muted">Không có trích dẫn hợp lệ cho ô này.</p>
              )}
            </div>
          )}
        </div>
      )}
    </div>
  )
}
