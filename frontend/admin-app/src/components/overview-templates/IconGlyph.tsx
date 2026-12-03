import { FileText } from 'lucide-react'
import { ICON_COMPONENTS } from './overviewIcons'

const LOOKUP: Record<string, (typeof ICON_COMPONENTS)[keyof typeof ICON_COMPONENTS]> = ICON_COMPONENTS

/** Render icon theo key (key lạ/null -> icon tài liệu mặc định) */
export function IconGlyph({ iconKey, className }: { iconKey: string | null; className?: string }) {
  const Icon = iconKey ? LOOKUP[iconKey] : undefined
  if (!Icon) return <FileText className={className} />
  return <Icon className={className} />
}
