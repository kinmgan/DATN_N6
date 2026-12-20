import type { AppraisalCell, AppraisalDisabledInfo, AppraisalFieldView, AppraisalSectionView, EnrichedCitationOut } from '@shared/index'
import { Ban, RotateCcw, Trash2 } from 'lucide-react'
import { CellValue } from './CellValue'
import { formatDateTime, formatPeriod } from './appraisalUtils'
import { useAppraisalContext } from './appraisalContext'

const REASON_TEXT: Record<string, string> = {
  WRONG_CITATION: 'Trích dẫn sai',
  HALLUCINATED_EVIDENCE: 'Bịa số liệu',
  MISSING_EVIDENCE: 'Thiếu bằng chứng',
  OUTDATED_SOURCE: 'Nguồn hết hiệu lực',
  CALCULATION_ERROR: 'Sai tính toán',
  WRONG_SCOPE_AGGREGATION: 'Sai phạm vi tổng hợp',
  UNJUSTIFIED_REASONING: 'Suy luận thiếu căn cứ',
  POLICY_VIOLATION: 'Vi phạm quy định',
  CONTRADICTORY_CONCLUSION: 'Kết luận mâu thuẫn',
  OTHER: 'Lý do khác',
}

function cellAt(field: AppraisalFieldView, period: string | null, rowIndex: number | null): AppraisalCell | undefined {
  return field.cells.find((c) => c.period === period && c.row_index === rowIndex)
}

/** Nhắc kiểm tra lại: field từng bị vô hiệu hóa ở một lần sinh trước, AI có thể sinh lại đúng giá trị sai cũ */
export function PreviouslyDisabledBadge({ info }: { info: AppraisalDisabledInfo | null }) {
  if (!info) return null
  const reasons = info.reasons.map((r) => REASON_TEXT[r] ?? r).join(', ')
  const detail = [reasons, info.comment && `“${info.comment}”`].filter(Boolean).join(' · ')
  return (
    <span
      title={`${info.by_name ?? 'Chuyên viên'} đã vô hiệu hóa lúc ${formatDateTime(info.at)}${detail ? ` · ${detail}` : ''}`}
      className="text-[11px] font-normal normal-case tracking-normal rounded border border-amber-300 bg-amber-50 px-1 text-amber-900 appraisal-noprint"
    >
      Từng bị tắt ở lần sinh trước
    </span>
  )
}

interface FieldNameProps {
  section: AppraisalSectionView
  field: AppraisalFieldView
}

/** Tên field kèm nút vô hiệu hóa / bật lại */
function FieldName({ section, field }: FieldNameProps) {
  const ctx = useAppraisalContext()
  return (
    <span className="inline-flex items-center gap-1.5">
      <span className={field.deleted ? 'line-through text-muted' : ''}>{field.name}</span>
      {field.deleted && (
        <span className="text-[10px] rounded border border-slate-300 bg-slate-100 px-1 text-slate-600">
          Đã bỏ khỏi template
        </span>
      )}
      <PreviouslyDisabledBadge info={field.previously_disabled} />
      {!ctx.readOnly && !field.disabled && (
        <button
          type="button"
          title="Vô hiệu hóa field này"
          onClick={() => ctx.onDisableField(section, field)}
          className="opacity-0 group-hover:opacity-100 text-muted hover:text-red-600 transition-opacity cursor-pointer appraisal-noprint"
        >
          <Ban className="w-3.5 h-3.5" />
        </button>
      )}
    </span>
  )
}

/** Dòng thu gọn của field bị vô hiệu hóa */
export function DisabledNotice({ field, colSpan }: { field: AppraisalFieldView; colSpan?: number }) {
  const ctx = useAppraisalContext()
  const d = field.disabled
  if (!d) return null
  const content = (
    <div className="flex flex-wrap items-center gap-x-2 gap-y-0.5 text-xs text-muted">
      <Ban className="w-3.5 h-3.5 shrink-0" />
      <span className="line-through">{field.name}</span>
      <span>
        Đã vô hiệu hóa bởi {d.by_name ?? 'chuyên viên'} lúc {formatDateTime(d.at)}
        {d.reasons.length > 0 && ` · ${d.reasons.map((r) => REASON_TEXT[r] ?? r).join(', ')}`}
        {d.comment && ` · “${d.comment}”`}
      </span>
      {!ctx.readOnly && (
        <button
          type="button"
          onClick={() => ctx.onEnableField(field)}
          className="inline-flex items-center gap-1 text-accent hover:underline cursor-pointer appraisal-noprint"
        >
          <RotateCcw className="w-3 h-3" /> Bật lại
        </button>
      )}
    </div>
  )
  return colSpan ? (
    <tr className="appraisal-field-disabled">
      <td colSpan={colSpan} className="px-3 py-1.5 bg-surface/60">
        {content}
      </td>
    </tr>
  ) : (
    <div className="appraisal-field-disabled px-3 py-1.5 bg-surface/60 rounded-lg">{content}</div>
  )
}

interface SectionTableProps {
  section: AppraisalSectionView
  onSelectCitation: (citation: EnrichedCitationOut) => void
}

const TH = 'px-3 py-2 text-left text-[11px] font-semibold uppercase tracking-wide text-muted'
const TD = 'px-3 py-2 align-top text-sm text-body border-t border-line/60'

export function SectionTable({ section, onSelectCitation }: SectionTableProps) {
  const fields = section.fields.filter((f) => f.source_type !== 'COMMENTARY')
  if (fields.length === 0) return null

  if (section.layout === 'LIST') {
    const columns = fields.filter((f) => !f.disabled)
    const disabled = fields.filter((f) => f.disabled)
    return (
      <div className="space-y-1.5">
        {disabled.map((f) => (
          <DisabledNotice key={f.field_id} field={f} />
        ))}
        {section.row_count === 0 ? (
          <p className="text-sm text-muted italic px-1">Chưa có dòng dữ liệu.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full border-collapse">
              <thead>
                <tr>
                  <th className={TH}>#</th>
                  {columns.map((f) => (
                    <th key={f.field_id} className={`${TH} group`}>
                      <FieldName section={section} field={f} />
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {Array.from({ length: section.row_count }, (_, i) => (
                  <tr key={i}>
                    <td className={`${TD} text-muted`}>{i + 1}</td>
                    {columns.map((f) => (
                      <td key={f.field_id} className={TD}>
                        <CellValue cell={cellAt(f, null, i)} onSelectCitation={onSelectCitation} />
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    )
  }

  const periods = section.layout === 'PERIOD' ? section.periods : [null]
  const colSpan = periods.length + 1
  return (
    <div className="overflow-x-auto">
      <table className="w-full border-collapse">
        {section.layout === 'PERIOD' && (
          <thead>
            <tr>
              <th className={TH}>Chỉ tiêu</th>
              {periods.map((p) => (
                <th key={p} className={`${TH} text-right`}>
                  {formatPeriod(p as string)}
                </th>
              ))}
            </tr>
          </thead>
        )}
        <tbody>
          {fields.map((f) =>
            f.disabled ? (
              <DisabledNotice key={f.field_id} field={f} colSpan={colSpan} />
            ) : (
              <tr key={f.field_id} className="group hover:bg-earth-soft/70 transition-colors">
                <td className={`${TD} font-medium text-heading`}>
                  <FieldName section={section} field={f} />
                </td>
                {periods.map((p) => (
                  <td key={p ?? 'single'} className={`${TD} ${section.layout === 'PERIOD' ? 'text-right' : ''}`}>
                    <CellValue cell={cellAt(f, p, null)} onSelectCitation={onSelectCitation} />
                  </td>
                ))}
              </tr>
            ),
          )}
        </tbody>
      </table>
    </div>
  )
}

export function RemoveFromPageButton({ onClick }: { onClick: () => void }) {
  return (
    <button
      type="button"
      onClick={onClick}
      className="inline-flex items-center gap-1 rounded-lg border border-slate-300 bg-surface-elevated px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50 cursor-pointer appraisal-noprint"
    >
      <Trash2 className="w-3.5 h-3.5" /> Gỡ khỏi trang
    </button>
  )
}
