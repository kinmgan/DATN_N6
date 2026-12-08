import { LayoutGrid } from 'lucide-react'
import { OVERVIEW_ICON_MAP } from './iconMap'

export function OverviewIcon({ iconKey, className }: { iconKey: string | null; className?: string }) {
  const Icon = iconKey ? OVERVIEW_ICON_MAP[iconKey] : undefined
  if (!Icon) return <LayoutGrid className={className} />
  return <Icon className={className} />
}
