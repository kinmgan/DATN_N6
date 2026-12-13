import { NodeSelection } from '@tiptap/pm/state'
import type { EditorView } from '@tiptap/pm/view'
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

/** Vị trí khối đang được kéo bằng tay cầm (null khi không kéo) */
let draggedBlockPos: number | null = null

/**
 * Xử lý thả khối kéo từ tay cầm: tự di chuyển khối cấp cao nhất tới ranh giới gần con trỏ nhất,
 * không phụ thuộc cơ chế thả mặc định của ProseMirror (vốn không di chuyển được khối atom).
 */
export function handleBlockDrop(view: EditorView, event: DragEvent | globalThis.DragEvent): boolean {
  const from = draggedBlockPos
  draggedBlockPos = null
  if (from === null) return false
  const { doc } = view.state
  const node = doc.nodeAt(from)
  const hit = view.posAtCoords({ left: event.clientX, top: event.clientY })
  if (!node || !hit) return true
  const $pos = doc.resolve(hit.pos)
  let target = hit.pos
  if ($pos.depth >= 1) {
    const start = $pos.before(1)
    const block = doc.child($pos.index(0))
    const dom = view.nodeDOM(start)
    const rect = dom instanceof HTMLElement ? dom.getBoundingClientRect() : null
    const after = rect ? event.clientY > rect.top + rect.height / 2 : false
    target = after ? start + block.nodeSize : start
  }
  event.preventDefault()
  const end = from + node.nodeSize
  if (target >= from && target <= end) return true
  const tr = view.state.tr.delete(from, end)
  tr.insert(target > from ? target - node.nodeSize : target, node)
  view.dispatch(tr.scrollIntoView())
  return true
}

/** Chọn khối rồi ghi nhớ vị trí để handleBlockDrop di chuyển khi thả */
function startBlockDrag(editor: Editor, pos: number, dataTransfer: DataTransfer): boolean {
  const { view } = editor
  if (!view.state.doc.nodeAt(pos)) return false
  draggedBlockPos = pos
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
  // dragend đến sau drop; chờ một nhịp rồi mới xóa để handleBlockDrop kịp đọc
  window.setTimeout(() => {
    draggedBlockPos = null
  }, 0)
}

/** Tay cầm kiểu Notion ở lề trái mỗi khối: "+" chèn khối mới bên dưới (mở menu "/"), "⋮⋮" kéo đổi thứ tự (cả khối AI lẫn khối người dùng) */
export function BlockHandle({ editor, containerRef }: BlockHandleProps) {
  const [hover, setHover] = useState<HoverBlock | null>(null)

  useEffect(() => {
    const container = containerRef.current
    if (!container) return
    const onMove = (ev: MouseEvent) => {
      if (draggedBlockPos !== null) return
      const next = findBlockAt(editor, container, ev.clientY)
      setHover((prev) => (prev?.pos === next?.pos && prev?.top === next?.top ? prev : next))
    }
    const onLeave = () => {
      if (draggedBlockPos === null) setHover(null)
    }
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
