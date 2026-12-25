import type { AppraisalSectionView } from '@shared/index'
import { AlertCircle, ArrowDown, ChevronDown, ChevronRight, Eye, EyeOff, Loader2, PenLine, RefreshCw } from 'lucide-react'
import { CommentaryBlock } from './CommentaryBlock'
import { RemoveFromPageButton, SectionTable } from './SectionTable'
import { SECTION_LABEL_META, STATUS_TEXT, formatDateTime } from './appraisalUtils'
import { useAppraisalContext } from './appraisalContext'

const OVERALL_ASSESSMENT_TITLE = 'Đánh giá tổng hợp'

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

  return (
    <section
      data-selection-source={section.title}
      data-selection-section-id={section.section_id}
      className={`rounded-xl bg-white overflow-hidden transition-shadow ${
        section.deleted
          ? 'border border-dashed border-slate-300'
          : 'border border-slate-200/90 shadow-[0_1px_2px_rgba(15,23,42,0.04)]'
      } ${hidden ? 'appraisal-block-hidden' : ''}`}
    >
      {/* Thanh tiêu đề khối */}
      <div
        className={`flex flex-wrap items-center gap-2 px-4 py-3 bg-slate-50/80 ${
          !hidden ? 'border-b border-slate-200/80' : ''
        }`}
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

        <h3 className="text-[15px] font-semibold tracking-tight text-slate-900">{section.title}</h3>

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
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-xs font-medium text-slate-700 shadow-2xs hover:bg-slate-50 hover:border-slate-300 hover:text-[#123A4D] disabled:opacity-50 disabled:cursor-not-allowed transition-colors cursor-pointer"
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

          <SectionTable section={section} onSelectCitation={ctx.onSelectCitation} />

          {section.commentary && (
            <div className="px-4 py-3.5 border-t border-slate-100 bg-slate-50/30">
              <CommentaryBlock section={section} onSelectCitation={ctx.onSelectCitation} />
            </div>
          )}

          {section.title.trim() === OVERALL_ASSESSMENT_TITLE && !section.deleted && (
            <div className="px-4 py-3 border-t border-slate-200/80 bg-[#F8FAFC] flex flex-wrap items-center justify-between gap-3 appraisal-noprint">
              <p className="text-xs text-slate-500">
                Nêu quyết định đề xuất, số tiền, thời hạn, điều kiện và lý do chính.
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
                  <button
                    type="button"
                    onClick={() => ctx.onWriteConclusion(section.section_id)}
                    className="inline-flex items-center gap-1.5 rounded-lg bg-[#123A4D] px-3 py-1.5 text-xs font-medium text-white shadow-2xs hover:bg-[#0D2B3A] transition-colors cursor-pointer"
                  >
                    <PenLine className="w-3.5 h-3.5" />
                    Viết kết luận
                  </button>
                )
              )}
            </div>
          )}
        </div>
      )}
    </section>
  )
}
