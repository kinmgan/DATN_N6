import { type RefObject, useCallback, useEffect, useState } from 'react'

export interface TextSelectionInfo {
  /** Đoạn văn bản đang được bôi đen (đã gọn khoảng trắng) */
  text: string
  /** Tiêu đề khối chứa đoạn bôi đen (lấy từ data-selection-source) */
  source: string
  /** Section chứa đoạn bôi đen (data-selection-section-id); trống với văn bản soạn tự do */
  sectionId?: string
  /** Vị trí (toạ độ viewport) để đặt nút nổi cạnh đoạn bôi đen */
  rect: { top: number; left: number; bottom: number; right: number }
}

export const SELECTION_SOURCE_ATTR = 'data-selection-source'
export const SELECTION_SECTION_ATTR = 'data-selection-section-id'
const DEFAULT_MIN_LENGTH = 8

function findSourceElement(node: Node | null, root: HTMLElement): HTMLElement | null {
  let el: HTMLElement | null =
    node instanceof HTMLElement ? node : (node?.parentElement ?? null)
  while (el && el !== root) {
    if (el.hasAttribute(SELECTION_SOURCE_ATTR)) return el
    el = el.parentElement
  }
  return null
}

/**
 * Theo dõi đoạn văn bản được bôi đen bên trong `containerRef`.
 * Chỉ nhận đoạn nằm trọn trong một phần tử có thuộc tính `data-selection-source`.
 */
export function useTextSelection(
  containerRef: RefObject<HTMLElement | null>,
  minLength: number = DEFAULT_MIN_LENGTH,
) {
  const [selection, setSelection] = useState<TextSelectionInfo | null>(null)

  const clear = useCallback(() => {
    setSelection(null)
    window.getSelection()?.removeAllRanges()
  }, [])

  useEffect(() => {
    function evaluate() {
      const root = containerRef.current
      const sel = window.getSelection()
      if (!root || !sel || sel.rangeCount === 0 || sel.isCollapsed) {
        setSelection(null)
        return
      }
      const range = sel.getRangeAt(0).cloneRange()
      // Vùng chọn phải nằm trong nội dung trang thẩm định
      if (!root.contains(range.startContainer) || !root.contains(range.endContainer)) {
        setSelection(null)
        return
      }
      // Văn bản soạn tự do (ngoài khối AI) không có data-selection-source: vẫn cho hỏi, chỉ thiếu tên mục
      const startSource = findSourceElement(range.startContainer, root)
      // Bấm ba lần thường kéo vùng chọn sang khối kế tiếp: chỉ giữ phần nằm trong khối bắt đầu
      if (startSource && findSourceElement(range.endContainer, root) !== startSource) {
        range.setEnd(startSource, startSource.childNodes.length)
      }
      const text = range.toString().replace(/\s+/g, ' ').trim()
      if (text.length < minLength) {
        setSelection(null)
        return
      }
      const r = range.getBoundingClientRect()
      setSelection({
        text,
        source: startSource?.getAttribute(SELECTION_SOURCE_ATTR) ?? '',
        sectionId: startSource?.getAttribute(SELECTION_SECTION_ATTR) ?? undefined,
        rect: { top: r.top, left: r.left, bottom: r.bottom, right: r.right },
      })
    }

    // Chờ trình duyệt chốt vùng chọn (nhất là khi bấm đôi/ba) rồi mới đọc
    const onPointerUp = (event: MouseEvent) => {
      // Bấm vào nút "Hỏi về đoạn này" hay khung hỏi nhanh thì không đánh giá lại vùng chọn
      if (event.target instanceof Element && !containerRef.current?.contains(event.target)) return
      window.setTimeout(evaluate, 0)
    }
    const onKeyUp = (event: KeyboardEvent) => {
      if (event.shiftKey || event.key === 'Shift') evaluate()
    }
    const onSelectionChange = () => {
      const sel = window.getSelection()
      const root = containerRef.current
      // Vùng chọn biến mất hoặc rời khỏi nội dung: gỡ nút nổi để không bị treo trên màn hình
      if (!sel || sel.isCollapsed || !root || !sel.anchorNode || !root.contains(sel.anchorNode)) {
        setSelection(null)
      }
    }

    // Lắng nghe ở document vì vùng nội dung có thể xuất hiện sau khi dữ liệu tải xong;
    // evaluate() tự kiểm tra vùng chọn nằm trong containerRef
    document.addEventListener('mouseup', onPointerUp)
    document.addEventListener('keyup', onKeyUp)
    document.addEventListener('selectionchange', onSelectionChange)
    return () => {
      document.removeEventListener('mouseup', onPointerUp)
      document.removeEventListener('keyup', onKeyUp)
      document.removeEventListener('selectionchange', onSelectionChange)
    }
  }, [containerRef, minLength])

  return { selection, clear }
}
