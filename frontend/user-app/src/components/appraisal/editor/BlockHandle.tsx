import { NodeSelection } from '@tiptap/pm/state'
import type { Editor } from '@tiptap/react'
import { GripVertical, Plus } from 'lucide-react'
import { type DragEvent, type RefObject, useEffect, useState } from 'react'

interface HoverBlock {
  pos: number
  top: number
}

interface BlockHandleProps {
  editor: Editor
  /** Khung bao editor (position: relative), dùng để tính vị trí tay cầm */
  containerRef: RefObject<HTMLDivElement | null>
}

/** Tìm khối cấp cao nhất đang nằm ngang với con trỏ chuột (chỉ xét tọa độ dọc để tay cầm không biến mất khi rê sang lề) */
function findBlockAt(editor: Editor, container: HTMLElement, clientY: number): HoverBlock | null {
  const cRect = container.getBoundingClientRect()
  let found: (HoverBlock & { bottom: number }) | null = null
  editor.state.doc.forEach((_node, offset) => {
    const dom = editor.view.nodeDOM(offset)
    if (!(dom instanceof HTMLElement)) return
    const r = dom.getBoundingClientRect()
    if (r.top <= clientY + 2) found = { pos: offset, top: r.top - cRect.top, bottom: r.bottom }
  })
  const hit = found as (HoverBlock & { bottom: number }) | null
  if (!hit || clientY > hit.bottom + 24) return null
  return { pos: hit.pos, top: hit.top }
}

/** Chọn khối rồi giao cho ProseMirror xử lý thả (di chuyển, không sao chép) */
function startBlockDrag(editor: Editor, pos: number, dataTransfer: DataTransfer): boolean {
  const { view } = editor
  if (!view.state.doc.nodeAt(pos)) return false
  const selection = NodeSelection.create(view.state.doc, pos)
  view.dispatch(view.state.tr.setSelection(selection))
  view.dragging = { slice: selection.content(), move: true }
  const dom = view.nodeDOM(pos)
  if (dom instanceof HTMLElement) dataTransfer.setDragImage(dom, 0, 0)
  dataTransfer.effectAllowed = 'move'
  dataTransfer.setData('text/plain', ' ')
  return true
}

function endBlockDrag(editor: Editor) {
  editor.view.dragging = null
}

/** Tay cầm kiểu Notion ở lề trái mỗi khối: "+" chèn khối mới bên dưới (mở menu "/"), "⋮⋮" kéo đổi thứ tự (cả khối AI lẫn khối người dùng) */
export function BlockHandle({ editor, containerRef }: BlockHandleProps) {
  const [hover, setHover] = useState<HoverBlock | null>(null)

  useEffect(() => {
    const container = containerRef.current
    if (!container) return
    const onMove = (ev: MouseEvent) => {
      const next = findBlockAt(editor, container, ev.clientY)
      setHover((prev) => (prev?.pos === next?.pos && prev?.top === next?.top ? prev : next))
    }
    const onLeave = () => setHover(null)
    container.addEventListener('mousemove', onMove)
    container.addEventListener('mouseleave', onLeave)
    editor.on('update', onLeave)
    return () => {
      container.removeEventListener('mousemove', onMove)
      container.removeEventListener('mouseleave', onLeave)
      editor.off('update', onLeave)
    }
  }, [editor, containerRef])

  if (!hover) return null

  const insertBelow = () => {
    const node = editor.state.doc.nodeAt(hover.pos)
    if (!node) return
    const after = hover.pos + node.nodeSize
    // Chèn đoạn mới chứa "/" để menu chọn loại khối tự mở
    editor
      .chain()
      .insertContentAt(after, { type: 'paragraph', content: [{ type: 'text', text: '/' }] })
      .focus(after + 2)
      .run()
    setHover(null)
  }

  const onDragStart = (ev: DragEvent<HTMLButtonElement>) => {
    if (!startBlockDrag(editor, hover.pos, ev.dataTransfer)) ev.preventDefault()
  }

  const onDragEnd = () => endBlockDrag(editor)

  return (
    <div
      className="absolute left-0 z-10 flex items-center gap-0.5 appraisal-noprint"
      style={{ top: hover.top }}
      contentEditable={false}
    >
      <button
        type="button"
        title="Thêm khối bên dưới"
        onMouseDown={(ev) => ev.preventDefault()}
        onClick={insertBelow}
        className="rounded p-1 text-muted hover:bg-surface hover:text-heading cursor-pointer"
      >
        <Plus className="w-4 h-4" />
      </button>
      <button
        type="button"
        title="Kéo để đổi thứ tự"
        draggable
        onDragStart={onDragStart}
        onDragEnd={onDragEnd}
        className="rounded p-1 text-muted hover:bg-surface hover:text-heading cursor-grab active:cursor-grabbing"
      >
        <GripVertical className="w-4 h-4" />
      </button>
    </div>
  )
}
