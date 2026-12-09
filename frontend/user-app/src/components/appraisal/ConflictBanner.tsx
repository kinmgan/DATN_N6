import { AlertTriangle } from 'lucide-react'

import type { ConflictItem } from './appraisalUtils'

interface ConflictBannerProps {
  items: ConflictItem[]
  onKeepMine: (blockId: string) => void
  onUseTheirs: (blockId: string) => void
}

/** Danh sách khối có xung đột khi hai chuyên viên cùng sửa: chọn bản nào thì ghi nhận RESOLVE_CONFLICT */
export function ConflictBanner({ items, onKeepMine, onUseTheirs }: ConflictBannerProps) {
  if (items.length === 0) return null
  return (
    <div role="alert" className="rounded-xl border border-amber-300 bg-amber-50 px-4 py-3 space-y-3 appraisal-noprint">
      <p className="flex items-center gap-2 text-sm font-medium text-amber-900">
        <AlertTriangle className="w-4 h-4" />
        {items.length} khối bị sửa đồng thời bởi người khác. Chọn bản giữ lại cho từng khối.
      </p>
      {items.map((item) => (
        <div key={item.blockId} className="grid gap-2 md:grid-cols-2 text-sm">
          <div className="rounded-lg bg-surface-elevated border border-amber-200 p-2.5 space-y-1.5">
            <p className="text-[11px] font-semibold uppercase text-muted">Bản của bạn</p>
            <p className="whitespace-pre-wrap text-body">{item.mine || '(trống)'}</p>
            <button type="button" onClick={() => onKeepMine(item.blockId)} className="text-xs font-medium text-accent hover:underline cursor-pointer">
              Giữ bản của tôi
            </button>
          </div>
          <div className="rounded-lg bg-surface-elevated border border-amber-200 p-2.5 space-y-1.5">
            <p className="text-[11px] font-semibold uppercase text-muted">Bản của người khác</p>
            <p className="whitespace-pre-wrap text-body">{item.theirs || '(trống)'}</p>
            <button type="button" onClick={() => onUseTheirs(item.blockId)} className="text-xs font-medium text-accent hover:underline cursor-pointer">
              Dùng bản của họ
            </button>
          </div>
        </div>
      ))}
    </div>
  )
}
