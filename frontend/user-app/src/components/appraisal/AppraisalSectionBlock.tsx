import type { AppraisalSectionView } from '@shared/index'
import { AlertCircle, ChevronDown, ChevronRight, Eye, EyeOff, Loader2, RefreshCw } from 'lucide-react'
import { CommentaryBlock } from './CommentaryBlock'
import { RemoveFromPageButton, SectionTable } from './SectionTable'
import { SECTION_LABEL_META, STATUS_TEXT, formatDateTime } from './appraisalUtils'
import { useAppraisalContext } from './appraisalContext'

interface AppraisalSectionBlockProps {
  section: AppraisalSectionView
  hidden: boolean
  busy: boolean
  readOnly: boolean
  onToggleHidden: () => void
  onRemoveFromPage: () => void
}

/** Khối AI: bảng số liệu + nhận xét. Chỉ đọc; thao tác gồm sinh lại, ẩn/hiện, gỡ khỏi trang (section đã bỏ) */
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

  const header = (
    <div className="flex flex-wrap items-center gap-2">
      <button
        type="button"
        onClick={onToggleHidden}
        disabled={readOnly}
        title={hidden ? 'Hiện khối' : 'Ẩn khối'}
        className="text-muted hover:text-heading disabled:opacity-40 cursor-pointer appraisal-noprint"
      >
        {hidden ? <ChevronRight className="w-4 h-4" /> : <ChevronDown className="w-4 h-4" />}
      </button>
      <h3 className="text-base font-semibold text-heading">{section.title}</h3>
      <span
        className={`text-[11px] rounded-full border px-2 py-0.5 appraisal-noprint ${
          section.status === 'FAILED'
            ? 'border-red-200 bg-red-50 text-red-700'
            : section.status === 'GENERATING'
              ? 'border-sky-200 bg-sky-50 text-sky-700'
              : 'border-line bg-surface text-muted'
        }`}
      >
        {generating ? 'Đang sinh' : STATUS_TEXT[section.status]}
      </span>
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
          <span className="hidden md:inline text-[11px] text-muted">
            Sinh lúc {formatDateTime(section.generation.created_at)}
          </span>
        )}
        {section.deleted && !readOnly && <RemoveFromPageButton onClick={onRemoveFromPage} />}
        {!section.deleted && (
          <button
            type="button"
            disabled={readOnly || generating}
            onClick={() => ctx.onRegenerate(section)}
            className="inline-flex items-center gap-1 rounded-lg border border-line bg-surface-elevated px-2.5 py-1 text-xs font-medium text-heading hover:bg-surface disabled:opacity-50 disabled:cursor-not-allowed cursor-pointer"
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
          className="rounded-lg border border-line bg-surface-elevated p-1.5 text-muted hover:text-heading disabled:opacity-40 cursor-pointer"
        >
          {hidden ? <Eye className="w-3.5 h-3.5" /> : <EyeOff className="w-3.5 h-3.5" />}
        </button>
      </div>
    </div>
  )

  return (
    <section
      data-selection-source={section.title}
      className={`rounded-2xl border bg-surface-elevated shadow-2xs ${
        section.deleted ? 'border-slate-300 border-dashed' : 'border-line'
      } ${hidden ? 'appraisal-block-hidden' : ''}`}
    >
      <div className="px-4 py-3">{header}</div>
      {!hidden && (
        <div className="px-4 pb-4 space-y-3">
          {section.status === 'FAILED' && (
            <div className="flex items-start gap-2 rounded-xl border border-red-200 bg-red-50/90 px-3 py-2 text-xs text-red-700">
              <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
              <span>
                {section.error ?? 'Lượt sinh bị lỗi.'}
                {section.generation ? ' Đang hiển thị kết quả của lần sinh trước.' : ''}
              </span>
            </div>
          )}
          {section.status === 'NOT_GENERATED' && !generating && (
            <p className="text-sm text-muted italic">Chưa sinh. Bấm “Sinh” để AI lập mục này.</p>
          )}
          {generating && !section.generation && (
            <p className="flex items-center gap-2 text-sm text-sky-700">
              <Loader2 className="w-4 h-4 animate-spin" /> AI đang lập mục này, có thể mất vài phút...
            </p>
          )}
          <SectionTable section={section} onSelectCitation={ctx.onSelectCitation} />
          <CommentaryBlock section={section} onSelectCitation={ctx.onSelectCitation} />
        </div>
      )}
    </section>
  )
}
