import type { OverviewSectionOut } from '@shared/index'
import type { ReactNode } from 'react'

export interface OverviewGridProps {
  sections: OverviewSectionOut[]
  renderSection: (section: OverviewSectionOut) => ReactNode
}

/** Lưới 2 cột (1 cột trên màn hẹp): khối HALF chiếm 1 cột, FULL chiếm cả hàng. */
export function OverviewGrid({ sections, renderSection }: OverviewGridProps) {
  return (
    <div className="grid grid-cols-1 md:grid-cols-2 gap-4 items-start">
      {sections.map((section) => (
        <div
          key={section.section_id}
          className={section.width === 'FULL' ? 'md:col-span-2' : 'md:col-span-1'}
        >
          {renderSection(section)}
        </div>
      ))}
    </div>
  )
}
