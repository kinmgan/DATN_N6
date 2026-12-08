import type { SectionStyle, SectionWidth } from '@shared/index'
import { IconGlyph } from './IconGlyph'

const STYLE_CLASSES: Record<SectionStyle, { card: string; icon: string }> = {
  DEFAULT: { card: 'border-line bg-surface', icon: 'bg-page text-brand' },
  HIGHLIGHT: { card: 'border-brand/40 bg-brand/10', icon: 'bg-brand/20 text-brand' },
  WARNING: { card: 'border-amber-300 bg-amber-50', icon: 'bg-amber-100 text-amber-700' },
}

interface Props {
  title: string
  width: SectionWidth
  style: SectionStyle
  icon: string | null
}

/**
 * Xem trước khối: nội dung giả để admin thấy ngay độ rộng, kiểu và icon.
 * Hiển thị trong lưới 2 cột giống trang Tổng quan của chuyên viên.
 */
export function SectionPreviewCard({ title, width, style, icon }: Props) {
  const styles = STYLE_CLASSES[style]
  const half = width === 'HALF'

  return (
    <div className="grid grid-cols-2 gap-2" aria-label="Xem trước khối">
      <div className={`rounded-xl border p-3 ${styles.card} ${half ? 'col-span-1' : 'col-span-2'}`}>
        <div className="flex items-center gap-2">
          <div className={`w-7 h-7 rounded-lg flex items-center justify-center ${styles.icon}`}>
            <IconGlyph iconKey={icon} className="w-4 h-4" />
          </div>
          <div className="text-sm font-semibold text-heading truncate">
            {title.trim() || 'Tiêu đề khối'}
          </div>
        </div>
        <div className="mt-2.5 space-y-1.5 text-xs text-body">
          <div className="h-2 w-11/12 rounded bg-line/70" />
          <div className="h-2 w-9/12 rounded bg-line/70" />
          <div className="h-2 w-10/12 rounded bg-line/70" />
          <div className="pt-1 text-[11px] text-muted">Nội dung mẫu - bot sẽ tổng hợp từ hồ sơ</div>
        </div>
      </div>
      {half && (
        <div className="rounded-xl border border-dashed border-line p-3 text-[11px] text-muted flex items-center justify-center">
          Khối khác (nửa còn lại)
        </div>
      )}
    </div>
  )
}
