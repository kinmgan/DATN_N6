import { MessageCircleQuestion } from 'lucide-react'
import type { TextSelectionInfo } from '@/hooks/useTextSelection'

export interface SelectionAskButtonProps {
  selection: TextSelectionInfo
  onAsk: (selection: TextSelectionInfo) => void
}

const BUTTON_WIDTH = 150
const BUTTON_HEIGHT = 32

export function SelectionAskButton({ selection, onAsk }: SelectionAskButtonProps) {
  const { rect } = selection
  const maxLeft = Math.max(8, window.innerWidth - BUTTON_WIDTH - 8)
  const left = Math.min(Math.max(8, rect.left), maxLeft)
  // Ưu tiên đặt phía dưới đoạn chọn; nếu sát đáy màn hình thì đặt phía trên
  const below = rect.bottom + 8
  const top =
    below + BUTTON_HEIGHT > window.innerHeight ? Math.max(8, rect.top - BUTTON_HEIGHT - 8) : below

  return (
    <button
      type="button"
      // Giữ nguyên vùng bôi đen khi bấm nút
      onMouseDown={(event) => event.preventDefault()}
      onClick={() => onAsk(selection)}
      style={{ position: 'fixed', top, left }}
      className="z-40 inline-flex items-center gap-1.5 rounded-lg bg-brand px-3 py-1.5 text-xs font-medium text-white shadow-lg hover:opacity-90 transition-opacity cursor-pointer"
    >
      <MessageCircleQuestion className="w-3.5 h-3.5" />
      Hỏi về đoạn này
    </button>
  )
}
