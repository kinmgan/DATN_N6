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

/** Tách mã mục đầu dòng (VD: "A01 Giấy đề nghị..." -> code "A01", label "Giấy đề nghị...") */
function splitFieldCode(name: string): { code: string | null; label: string } {
  const match = /^([A-Z]{1,3}\d{2,3})\s+(.+)$/.exec(name.trim())
  if (!match) return { code: null, label: name }
  return { code: match[1], label: match[2] }
}

/** Nhắc kiểm tra lại: field từng bị vô hiệu hóa ở một lần sinh trước, AI có thể sinh lại đúng giá trị sai cũ */
export function PreviouslyDisabledBadge({ info }: { info: AppraisalDisabledInfo | null }) {
  if (!info) return null
  const reasons = info.reasons.map((r) => REASON_TEXT[r] ?? r).join(', ')
  const detail = [reasons, info.comment && `“${info.comment}”`].filter(Boolean).join(' · ')
  return (
    <span
      title={`${info.by_name ?? 'Chuyên viên'} đã vô hiệu hóa lúc ${formatDateTime(info.at)}${detail ? ` · ${detail}` : ''}`}
      className="text-[11px] font-normal normal-case tracking-normal rounded border border-amber-300 bg-amber-50 px-1.5 py-0.5 text-amber-900 appraisal-noprint"
    >
      Từng bị tắt ở lần sinh trước
    </span>
  )
}

interface FieldNameProps {
  section: AppraisalSectionView
  field: AppraisalFieldView
}

/** Tên field kèm mã mục (nếu có) và nút vô hiệu hóa / bật lại */
function FieldName({ section, field }: FieldNameProps) {
  const ctx = useAppraisalContext()
  const { code, label } = splitFieldCode(field.name)
  return (
    <span className="inline-flex items-center gap-2">
      {code && (
        <span className="font-mono text-[11px] font-semibold tracking-tight rounded bg-slate-100 border border-slate-200/80 px-1.5 py-0.5 text-slate-600 shrink-0">
          {code}
        </span>
      )}
      <span className={field.deleted ? 'line-through text-slate-400' : ''}>{label}</span>
      {field.deleted && (
        <span className="text-[10px] rounded border border-slate-300 bg-slate-100 px-1.5 py-0.5 text-slate-600">
          Đã bỏ khỏi template
        </span>
      )}
      <PreviouslyDisabledBadge info={field.previously_disabled} />
      {!ctx.readOnly && !field.disabled && (
        <button
          type="button"
          title="Vô hiệu hóa field này"
          onClick={() => ctx.onDisableField(section, field)}
          className="opacity-0 group-hover:opacity-100 text-slate-400 hover:text-red-600 transition-opacity cursor-pointer appraisal-noprint"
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
    <div className="flex flex-wrap items-center gap-x-2 gap-y-0.5 text-xs text-slate-500">
      <Ban className="w-3.5 h-3.5 shrink-0 text-slate-400" />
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
          className="inline-flex items-center gap-1 font-medium text-[#123A4D] hover:underline cursor-pointer appraisal-noprint"
        >
          <RotateCcw className="w-3 h-3" /> Bật lại
        </button>
      )}
    </div>
  )
  return colSpan ? (
    <tr className="appraisal-field-disabled">
      <td colSpan={colSpan} className="px-4 py-2 bg-slate-50/90">
        {content}
      </td>
    </tr>
  ) : (
    <div className="appraisal-field-disabled px-4 py-2 bg-slate-50/90 rounded-lg">{content}</div>
  )
}

interface SectionTableProps {
  section: AppraisalSectionView
  onSelectCitation: (citation: EnrichedCitationOut) => void
}

const TH = 'px-4 py-2.5 text-left text-[11px] font-semibold uppercase tracking-wider text-slate-500 bg-slate-50/60 border-b border-slate-200/80'
const TD = 'px-4 py-3 align-top text-[13.5px] leading-relaxed text-slate-700 break-words'

export function SectionTable({ section, onSelectCitation }: SectionTableProps) {
  const fields = section.fields.filter((f) => f.source_type !== 'COMMENTARY')
  if (fields.length === 0) return null

  if (section.layout === 'LIST') {
    const columns = fields.filter((f) => !f.disabled)
    const disabled = fields.filter((f) => f.disabled)
    return (
      <div className="divide-y divide-slate-100">
        {disabled.map((f) => (
          <DisabledNotice key={f.field_id} field={f} />
        ))}
        {section.row_count === 0 ? (
          <p className="text-xs text-slate-400 px-4 py-4">Chưa có dòng dữ liệu.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full border-collapse">
              <thead>
                <tr>
                  <th className={`${TH} w-10`}>#</th>
                  {columns.map((f) => (
                    <th key={f.field_id} className={`${TH} group`}>
                      <FieldName section={section} field={f} />
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {Array.from({ length: section.row_count }, (_, i) => (
                  <tr key={i} className="hover:bg-slate-50/75 transition-colors">
                    <td className={`${TD} text-slate-400 tabular-nums`}>{i + 1}</td>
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
  const isPeriod = section.layout === 'PERIOD'
  const colSpan = periods.length + 1
  return (
    <div className="overflow-x-auto">
      <table className={`w-full border-collapse ${!isPeriod ? 'table-fixed' : ''}`}>
        {isPeriod && (
          <thead>
            <tr>
              <th className={TH}>Chỉ tiêu</th>
              {periods.map((p) => (
                <th key={p} className={`${TH} text-right tabular-nums`}>
                  {formatPeriod(p as string)}
                </th>
              ))}
            </tr>
          </thead>
        )}
        <tbody className="divide-y divide-slate-100">
          {fields.map((f) =>
            f.disabled ? (
              <DisabledNotice key={f.field_id} field={f} colSpan={colSpan} />
            ) : (
              <tr key={f.field_id} className="group hover:bg-slate-50/80 transition-colors">
                <td className={`${TD} font-medium text-slate-800 ${!isPeriod ? 'w-[44%]' : ''}`}>
                  <FieldName section={section} field={f} />
                </td>
                {periods.map((p) => (
                  <td
                    key={p ?? 'single'}
                    className={`${TD} ${isPeriod ? 'text-right tabular-nums' : 'w-[56%] [overflow-wrap:anywhere] text-left'}`}
                  >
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
      className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50 cursor-pointer appraisal-noprint"
    >
      <Trash2 className="w-3.5 h-3.5" /> Gỡ khỏi trang
    </button>
  )
}
