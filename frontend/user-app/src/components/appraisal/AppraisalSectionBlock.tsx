import type { AppraisalSectionView } from '@shared/index'
import { AlertCircle, ArrowDown, CheckCircle2, ChevronDown, ChevronRight, Eye, EyeOff, Loader2, RefreshCw, RotateCcw, ShieldAlert, XCircle } from 'lucide-react'
import { CommentaryBlock } from './CommentaryBlock'
import { RemoveFromPageButton, SectionTable } from './SectionTable'
import { SECTION_LABEL_META, STATUS_TEXT, formatDateTime } from './appraisalUtils'
import { useAppraisalContext } from './appraisalContext'

const OVERALL_ASSESSMENT_TITLE = 'Đánh giá tổng hợp'
const PILLAR_VERDICT_CODE = 'danh_gia_tru_cot'
const DETAIL_SUMMARY_TITLES = new Set([
  'Nhận định kinh doanh',
  'Nhận định tài chính',
  'Nhận định phương án vay',
  'Nhận định tài sản bảo đảm',
])

function pillarVerdictStyle(value: string | null): { text: string; pill: string; dot: string; border: string } {
  const norm = (value ?? '').trim().toLowerCase()
  if (norm === 'đạt') {
    return {
      text: 'Đạt',
      pill: 'border-emerald-200/90 bg-emerald-50/90 text-emerald-800 hover:border-emerald-300 hover:bg-emerald-100/70',
      dot: 'bg-emerald-500',
      border: 'border-l-[3px] border-l-emerald-500',
    }
  }
  if (norm === 'không đạt') {
    return {
      text: 'Không đạt',
      pill: 'border-rose-200/90 bg-rose-50/90 text-rose-800 hover:border-rose-300 hover:bg-rose-100/70',
      dot: 'bg-rose-500',
      border: 'border-l-[3px] border-l-rose-500',
    }
  }
  if (norm === 'cần làm rõ' || norm === 'cần bổ sung') {
    return {
      text: value ?? 'Cần làm rõ',
      pill: 'border-amber-200/90 bg-amber-50/90 text-amber-900 hover:border-amber-300 hover:bg-amber-100/70',
      dot: 'bg-amber-500',
      border: 'border-l-[3px] border-l-amber-400',
    }
  }
  return {
    text: 'Chưa đánh giá',
    pill: 'border-slate-200/90 bg-white/90 text-slate-600 hover:border-slate-300 hover:text-slate-900',
    dot: 'bg-slate-400',
    border: 'border-l-[3px] border-l-amber-400',
  }
}

interface AppraisalSectionBlockProps {
  section: AppraisalSectionView
  hidden: boolean
  busy: boolean
  readOnly: boolean
  onToggleHidden: () => void
  onRemoveFromPage: () => void
}

/** Khối AI: thẻ có khung rõ ràng gồm thanh tiêu đề, bảng số liệu và nhận xét. */
export function AppraisalSectionBlock({
  section,
  hidden,
  busy,
  readOnly,
  onToggleHidden,
  onRemoveFromPage,
}: AppraisalSectionBlockProps) {
  const ctx = useAppraisalContext()
  const generating = busy || section.status === 'GENERATING'
  const isOverallAssessment = section.title.trim() === OVERALL_ASSESSMENT_TITLE
  const isDetailSummary = DETAIL_SUMMARY_TITLES.has(section.title.trim()) || isOverallAssessment
  const pillarVerdictField = isDetailSummary
    ? section.fields.find((f) => f.code === PILLAR_VERDICT_CODE && !f.disabled)
    : undefined
  const pillarAiValue = pillarVerdictField?.cells[0]?.display ?? pillarVerdictField?.cells[0]?.value_text ?? null
  const pillarOverride = pillarVerdictField?.override ?? null
  const pillarEffectiveValue = pillarOverride ? pillarOverride.value_text : pillarAiValue
  const showPillarControl = Boolean(pillarVerdictField && (pillarEffectiveValue || section.status === 'DONE'))
  const pillarStyle = showPillarControl ? pillarVerdictStyle(pillarEffectiveValue) : null
  const canOverridePillar = Boolean(
    pillarVerdictField && !readOnly && (pillarVerdictField.options?.length ?? 0) > 0,
  )
  const hasCriticalAlert =
    section.status === 'FAILED' ||
    section.labels.includes('CROSS_CHECK_ALERT') ||
    section.labels.includes('CIC_ID_MISMATCH')
  const hasWarningAlert = !hasCriticalAlert && section.labels.length > 0

  return (
    <section
      data-selection-source={section.title}
      data-selection-section-id={section.section_id}
      className={`rounded-xl bg-white overflow-hidden transition-shadow ${
        section.deleted
          ? 'border border-dashed border-slate-300'
          : isDetailSummary
            ? `border border-[#1B475D]/20 shadow-[0_2px_8px_rgba(27,71,93,0.07)] ${
                hasCriticalAlert
                  ? 'border-l-[3px] border-l-red-500'
                  : pillarStyle
                    ? pillarStyle.border
                    : hasWarningAlert
                      ? 'border-l-[3px] border-l-amber-400'
                      : 'border-l-[3px] border-l-[#1B475D]'
              }`
            : `border border-slate-200/90 shadow-[0_2px_6px_rgba(15,23,42,0.05)] ${
                hasCriticalAlert
                  ? 'border-l-[3px] border-l-red-500'
                  : hasWarningAlert
                    ? 'border-l-[3px] border-l-amber-400'
                    : ''
              }`
      } ${hidden ? 'appraisal-block-hidden' : ''}`}
    >
      {/* Thanh tiêu đề khối */}
      <div
        className={`flex flex-wrap items-center gap-2.5 px-4 py-3 ${
          isDetailSummary ? 'bg-[#E9F3F6]/85' : 'bg-[#F4F7F6]'
        } ${!hidden ? 'border-b border-slate-200/80' : ''}`}
      >
        <button
          type="button"
          onClick={onToggleHidden}
          disabled={readOnly}
          title={hidden ? 'Hiện khối' : 'Ẩn khối'}
          className="p-0.5 rounded text-slate-400 hover:text-slate-800 hover:bg-slate-200/60 disabled:opacity-40 transition-colors cursor-pointer appraisal-noprint"
        >
          {hidden ? <ChevronRight className="w-4 h-4" /> : <ChevronDown className="w-4 h-4" />}
        </button>

        <h3 className="text-[15px] leading-snug font-semibold tracking-tight text-slate-900">{section.title}</h3>

        {pillarStyle && pillarVerdictField && (
          canOverridePillar ? (
            <button
              type="button"
              onClick={() => ctx.onOverrideField(section, pillarVerdictField)}
              title="Bấm để xác nhận hoặc đổi đánh giá trụ cột"
              className={`inline-flex items-center gap-1.5 text-xs font-medium rounded-full border px-2.5 py-0.5 whitespace-nowrap transition-colors cursor-pointer ${pillarStyle.pill}`}
            >
              <span className={`w-1.5 h-1.5 rounded-full shrink-0 ${pillarStyle.dot}`} />
              <span>{pillarStyle.text}</span>
              <ChevronDown className="w-3 h-3 opacity-60 appraisal-noprint" />
            </button>
          ) : (
            <span
              className={`inline-flex items-center gap-1.5 text-xs font-medium rounded-full border px-2.5 py-0.5 whitespace-nowrap ${pillarStyle.pill}`}
            >
              <span className={`w-1.5 h-1.5 rounded-full shrink-0 ${pillarStyle.dot}`} />
              <span>{pillarStyle.text}</span>
            </span>
          )
        )}

        {section.status === 'NOT_GENERATED' && !generating && (
          <span className="text-[11px] font-medium rounded-full border border-slate-200 bg-white px-2 py-0.5 text-slate-500 appraisal-noprint">
            Chưa sinh
          </span>
        )}

        {(generating || section.status === 'FAILED') && (
          <span
            className={`inline-flex items-center gap-1 text-[11px] font-medium rounded-full border px-2 py-0.5 appraisal-noprint ${
              section.status === 'FAILED'
                ? 'border-red-200 bg-red-50 text-red-700'
                : 'border-sky-200 bg-sky-50 text-sky-700'
            }`}
          >
            {generating && <Loader2 className="w-3 h-3 animate-spin" />}
            {generating ? 'Đang sinh' : STATUS_TEXT[section.status]}
          </span>
        )}

        {section.labels.map((label) => (
          <span
            key={label}
            title={SECTION_LABEL_META[label].hint}
            className={`text-[11px] font-medium rounded-full border px-2 py-0.5 appraisal-noprint ${SECTION_LABEL_META[label].className}`}
          >
            {SECTION_LABEL_META[label].text}
          </span>
        ))}

        <div className="ml-auto flex items-center gap-1.5 appraisal-noprint">
          {section.generation && (
            <span className="hidden lg:inline text-[11px] text-slate-400 tabular-nums mr-1">
              {formatDateTime(section.generation.created_at)}
            </span>
          )}
          {section.deleted && !readOnly && <RemoveFromPageButton onClick={onRemoveFromPage} />}
          {!section.deleted && (
            <button
              type="button"
              disabled={readOnly || generating}
              onClick={() => ctx.onRegenerate(section)}
              className="inline-flex items-center gap-1.5 rounded-lg px-2 py-1 text-xs font-medium text-slate-500 hover:bg-slate-200/60 hover:text-[#123A4D] disabled:opacity-45 disabled:cursor-not-allowed transition-colors cursor-pointer"
            >
              {generating ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <RefreshCw className="w-3.5 h-3.5" />}
              {section.status === 'NOT_GENERATED' ? 'Sinh' : 'Sinh lại'}
            </button>
          )}
          <button
            type="button"
            disabled={readOnly}
            onClick={onToggleHidden}
            title={hidden ? 'Hiện khối' : 'Ẩn khối'}
            className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-200/60 hover:text-slate-700 disabled:opacity-40 transition-colors cursor-pointer"
          >
            {hidden ? <Eye className="w-3.5 h-3.5" /> : <EyeOff className="w-3.5 h-3.5" />}
          </button>
        </div>
      </div>

      {/* Thân khối: thông báo lỗi / trạng thái + bảng số liệu + nhận xét */}
      {!hidden && (
        <div>
          {section.status === 'FAILED' && (
            <div className="m-4 mb-0 flex items-start gap-2 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700">
              <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
              <span>
                {section.error ?? 'Lượt sinh bị lỗi.'}
                {section.generation ? ' Đang hiển thị kết quả của lần sinh trước.' : ''}
              </span>
            </div>
          )}
          {generating && !section.generation && (
            <div className="px-4 py-2.5 bg-sky-50/60 border-b border-sky-100 flex items-center gap-2 text-xs font-medium text-sky-700">
              <Loader2 className="w-3.5 h-3.5 animate-spin shrink-0" />
              <span>AI đang lập mục này, có thể mất vài phút...</span>
            </div>
          )}

          {pillarVerdictField && pillarOverride && (
            <div className="px-4 py-2 bg-slate-50/70 border-b border-slate-100 flex flex-wrap items-center justify-between gap-2 text-xs text-slate-500">
              <p className="min-w-0 leading-relaxed">
                <span className="font-medium text-[#123A4D]">Chuyên viên xác nhận</span>
                {pillarOverride.comment && <span className="text-slate-600"> · “{pillarOverride.comment}”</span>}
                <span> · {pillarOverride.by_name ?? 'Chuyên viên'}</span>
                <span className="text-slate-400"> · {formatDateTime(pillarOverride.at)}</span>
                {pillarAiValue && <span className="text-slate-400"> · AI gốc: {pillarAiValue}</span>}
              </p>
              {!readOnly && (
                <button
                  type="button"
                  onClick={() => ctx.onRevertOverride(section, pillarVerdictField)}
                  className="shrink-0 inline-flex items-center gap-1 text-[11px] font-medium text-slate-400 hover:text-slate-700 transition-colors cursor-pointer appraisal-noprint"
                >
                  <RotateCcw className="w-3 h-3" />
                  Dùng lại AI
                </button>
              )}
            </div>
          )}

          {pillarVerdictField && !pillarOverride && pillarVerdictField.previously_overridden && (
            <div className="px-4 py-1.5 bg-amber-50/40 border-b border-amber-100/80 text-[11px] text-amber-800/90 appraisal-noprint">
              Lần sinh trước chuyên viên đã xác nhận:{' '}
              <span className="font-medium">{pillarVerdictField.previously_overridden.value_text}</span>
              {pillarVerdictField.previously_overridden.comment && (
                <span className="text-amber-700/80"> · “{pillarVerdictField.previously_overridden.comment}”</span>
              )}
            </div>
          )}

          <SectionTable
            section={section}
            onSelectCitation={ctx.onSelectCitation}
            excludeFieldIds={showPillarControl && pillarVerdictField ? [pillarVerdictField.field_id] : undefined}
          />

          {section.commentary && (
            <div className="px-4 py-3.5 border-t border-slate-100 bg-slate-50/30">
              <CommentaryBlock section={section} onSelectCitation={ctx.onSelectCitation} />
            </div>
          )}

          {isOverallAssessment && !section.deleted && (
            <div className="px-4 py-3 border-t border-slate-200/80 bg-[#F8FAFC] flex flex-wrap items-center justify-between gap-3 appraisal-noprint">
              <p className="text-xs text-slate-600 font-medium">
                {ctx.hasConclusion
                  ? 'Đã lập phiếu kết luận của chuyên viên.'
                  : 'Chọn đề xuất để lập phiếu kết luận của chuyên viên:'}
              </p>
              {ctx.hasConclusion ? (
                <button
                  type="button"
                  onClick={ctx.onScrollToConclusion}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-[#123A4D] shadow-2xs hover:bg-slate-50 transition-colors cursor-pointer"
                >
                  <ArrowDown className="w-3.5 h-3.5" />
                  Xem kết luận
                </button>
              ) : (
                !readOnly && (
                  <div className="flex flex-wrap items-center gap-2">
                    <button
                      type="button"
                      onClick={() => ctx.onWriteConclusion(section.section_id, 'APPROVE')}
                      className="inline-flex items-center gap-1.5 rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-1.5 text-xs font-semibold text-emerald-800 hover:bg-emerald-100 transition-colors cursor-pointer"
                    >
                      <CheckCircle2 className="w-3.5 h-3.5" />
                      Đề xuất cho vay
                    </button>
                    <button
                      type="button"
                      onClick={() => ctx.onWriteConclusion(section.section_id, 'CONDITIONAL')}
                      className="inline-flex items-center gap-1.5 rounded-lg border border-amber-200 bg-amber-50 px-3 py-1.5 text-xs font-semibold text-amber-900 hover:bg-amber-100 transition-colors cursor-pointer"
                    >
                      <ShieldAlert className="w-3.5 h-3.5" />
                      Cho vay có điều kiện
                    </button>
                    <button
                      type="button"
                      onClick={() => ctx.onWriteConclusion(section.section_id, 'REJECT')}
                      className="inline-flex items-center gap-1.5 rounded-lg border border-red-200 bg-red-50 px-3 py-1.5 text-xs font-semibold text-red-700 hover:bg-red-100 transition-colors cursor-pointer"
                    >
                      <XCircle className="w-3.5 h-3.5" />
                      Từ chối
                    </button>
                  </div>
                )
              )}
            </div>
          )}
        </div>
      )}
    </section>
  )
}
