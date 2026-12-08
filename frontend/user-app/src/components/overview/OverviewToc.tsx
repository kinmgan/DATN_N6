import type { OverviewSectionOut } from '@shared/index'
import { OverviewIcon } from './OverviewIcon'
import { sectionAnchorId } from './overviewUtils'

export interface OverviewTocProps {
  sections: OverviewSectionOut[]
}

/** Mục lục bên trái: bấm để cuộn tới khối tương ứng. */
export function OverviewToc({ sections }: OverviewTocProps) {
  function scrollTo(sectionId: string) {
    document
      .getElementById(sectionAnchorId(sectionId))
      ?.scrollIntoView({ behavior: 'smooth', block: 'start' })
  }

  return (
    <nav aria-label="Mục lục tổng quan" className="space-y-1">
      <p className="px-2 pb-1 text-[11px] font-semibold uppercase tracking-wide text-muted">
        Mục lục
      </p>
      {sections.map((section) => {
              return (
          <button
            key={section.section_id}
            type="button"
            onClick={() => scrollTo(section.section_id)}
            className="w-full flex items-center gap-2 rounded-lg px-2 py-1.5 text-left text-xs text-body hover:bg-surface hover:text-heading transition-colors cursor-pointer"
          >
            <OverviewIcon iconKey={section.icon} className="w-3.5 h-3.5 shrink-0 text-muted" />
            <span className="truncate">{section.title}</span>
          </button>
        )
      })}
    </nav>
  )
}
