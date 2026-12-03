import type { EnrichedCitationOut, OverviewSectionOut, SectionStyle } from '@shared/index'
import { AlertCircle, BellDot, ChevronDown, ChevronUp, Loader2, RefreshCw } from 'lucide-react'
import { useMemo, useState } from 'react'
import {
  type CitationRenderContext,
  renderMarkdownContent,
} from '@/components/conversation/markdownRenderer'
import { buildNumberedCitations } from '@/components/investigation/citationUtils'
import { EvidenceCitationPanel } from '@/components/investigation/EvidenceCitationPanel'
import { OverviewIcon } from './OverviewIcon'
import { formatUpdatedAt, sectionAnchorId, type SectionViewState } from './overviewUtils'

const STYLE_CLASSES: Record<SectionStyle, { card: string; icon: string }> = {
  DEFAULT: { card: 'border-line bg-surface-elevated', icon: 'bg-surface text-brand' },
  HIGHLIGHT: {
    card: 'border-accent/50 bg-champagne-light/50',
    icon: 'bg-champagne-light text-accent-hover',
  },
  WARNING: { card: 'border-amber-300 bg-amber-50/70', icon: 'bg-amber-100 text-amber-700' },
}

export interface OverviewSectionCardProps {
  section: OverviewSectionOut
  viewState: SectionViewState
  onRefresh: (sectionId: string) => void
  onSelectCitation: (citation: EnrichedCitationOut) => void
}

function SkeletonBody() {
  return (
    <div className="space-y-2.5 animate-pulse" aria-label="Đang tổng hợp">
      <div className="h-3 w-11/12 rounded bg-platinum" />
      <div className="h-3 w-9/12 rounded bg-platinum" />
      <div className="h-3 w-10/12 rounded bg-platinum" />
      <div className="h-3 w-6/12 rounded bg-platinum" />
    </div>
  )
}

export function OverviewSectionCard({
  section,
  viewState,
  onRefresh,
  onSelectCitation,
}: OverviewSectionCardProps) {
  const [collapsed, setCollapsed] = useState(false)
  const styles = STYLE_CLASSES[section.style] ?? STYLE_CLASSES.DEFAULT
  const result = section.result
  const isGenerating = viewState === 'generating'

  const citeCtx: CitationRenderContext | undefined = useMemo(
    () =>
      result
        ? {
            byNumber: new Map(
              buildNumberedCitations(result.evidences).map((n) => [n.number, n.citation]),
            ),
            onSelect: onSelectCitation,
          }
        : undefined,
    [result, onSelectCitation],
  )

  return (
    <section
      id={sectionAnchorId(section.section_id)}
      className={`scroll-mt-4 rounded-2xl border p-4 shadow-2xs ${styles.card}`}
    >
      <header className="flex items-center gap-2.5">
        <div
          className={`w-8 h-8 rounded-lg flex items-center justify-center shrink-0 ${styles.icon}`}
        >
          <OverviewIcon iconKey={section.icon} className="w-4 h-4" />
        </div>
        <h2 className="flex-1 min-w-0 text-sm font-semibold text-heading truncate">
          {section.title}
        </h2>
        <button
          type="button"
          onClick={() => onRefresh(section.section_id)}
          disabled={isGenerating}
          title="Cập nhật khối này"
          aria-label={`Cập nhật ${section.title}`}
          className="inline-flex items-center gap-1 rounded-lg border border-line bg-surface-elevated px-2 py-1 text-[11px] font-medium text-muted hover:text-heading hover:bg-surface disabled:opacity-50 disabled:cursor-not-allowed transition-colors cursor-pointer"
        >
          <RefreshCw className={`w-3 h-3 ${isGenerating ? 'animate-spin' : ''}`} />
          Cập nhật
        </button>
        <button
          type="button"
          onClick={() => setCollapsed((c) => !c)}
          aria-expanded={!collapsed}
          aria-label={collapsed ? 'Mở rộng' : 'Thu gọn'}
          title={collapsed ? 'Mở rộng' : 'Thu gọn'}
          className="p-1 rounded-lg text-muted hover:text-heading hover:bg-surface transition-colors cursor-pointer"
        >
          {collapsed ? <ChevronDown className="w-4 h-4" /> : <ChevronUp className="w-4 h-4" />}
        </button>
      </header>

      {!collapsed && (
        <div className="mt-3 space-y-3">
          {viewState === 'generating' && (
            <>
              <p className="flex items-center gap-1.5 text-xs text-muted">
                <Loader2 className="w-3.5 h-3.5 animate-spin text-accent" />
                Đang tổng hợp...
              </p>
              <SkeletonBody />
            </>
          )}

          {viewState === 'failed' && (
            <div
              role="alert"
              className="flex items-start gap-2 rounded-xl border border-red-200 bg-red-50/90 px-3 py-2.5 text-xs text-red-700"
            >
              <AlertCircle className="w-3.5 h-3.5 mt-0.5 shrink-0" />
              <span className="flex-1">
                Chưa tổng hợp được nội dung này.{' '}
                <button
                  type="button"
                  onClick={() => onRefresh(section.section_id)}
                  className="font-semibold underline cursor-pointer"
                >
                  Thử lại
                </button>
              </span>
            </div>
          )}

          {viewState === 'empty' && (
            <p className="text-xs text-muted">Chưa có dữ liệu cho mục này.</p>
          )}

          {viewState === 'ready' && result && (
            <>
              <div className="space-y-1" data-selection-source={section.title}>
                {renderMarkdownContent(result.answer ?? '', citeCtx)}
              </div>
              {result.evidences.length > 0 && (
                <EvidenceCitationPanel
                  evidences={result.evidences}
                  onSelectCitation={onSelectCitation}
                />
              )}
              {result.is_stale && (
                <p
                  role="status"
                  className="inline-flex items-center gap-1 rounded-full border border-amber-300 bg-amber-50 px-2 py-0.5 text-[11px] font-medium text-amber-700"
                >
                  <BellDot className="w-3 h-3" />
                  Có dữ liệu mới, nên cập nhật
                </p>
              )}
              <p className="text-[11px] text-muted">
                Cập nhật lúc {formatUpdatedAt(result.generated_at)}
              </p>
            </>
          )}
        </div>
      )}
    </section>
  )
}
