import type { EditorView } from '@tiptap/pm/view'
import type { Editor } from '@tiptap/react'
import { GripVertical, Plus } from 'lucide-react'
import { type PointerEvent as ReactPointerEvent, type RefObject, useEffect, useRef, useState } from 'react'

interface HoverBlock {
  pos: number
  top: number
}

interface DropTarget {
  /** Vị trí chèn trong ProseMirror doc */
  targetPos: number
  /** Tọa độ Y của vạch chỉ vị trí thả so với containerRef */
  indicatorTop: number
}

interface ActiveDrag {
  fromPos: number
  x: number
  y: number
  domEl: HTMLElement | null
}

interface BlockHandleProps {
  editor: Editor
  /** Khung bao editor (position: relative), dùng để tính vị trí tay cầm */
  containerRef: RefObject<HTMLDivElement | null>
}

const AUTO_SCROLL_EDGE_PX = 120
const AUTO_SCROLL_MIN_PX_PER_SEC = 260
const AUTO_SCROLL_MAX_PX_PER_SEC = 1600

/** Tìm container cuộn dọc gần nhất bao quanh editor */
function findScrollContainer(el: HTMLElement | null): HTMLElement | null {
  let cur = el?.parentElement ?? null
  while (cur) {
    const style = window.getComputedStyle(cur)
    if (/(auto|scroll)/.test(style.overflowY) && cur.scrollHeight > cur.clientHeight + 1) {
      return cur
    }
    cur = cur.parentElement
  }
  return (document.scrollingElement as HTMLElement | null) ?? null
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

/**
 * Tính vị trí chèn (và tọa độ vạch chỉ vị trí thả) dựa theo danh sách các khối cấp cao nhất và tọa độ dọc con trỏ.
 * Hoạt động ổn định kể cả khi con trỏ ở khoảng trống giữa 2 thẻ hoặc ở lề trái.
 */
function computeDropTarget(
  view: EditorView,
  clientY: number,
  container?: HTMLElement | null,
): DropTarget | null {
  const blocks: Array<{ pos: number; end: number; top: number; bottom: number; mid: number }> = []
  view.state.doc.forEach((node, offset) => {
    const dom = view.nodeDOM(offset)
    if (!(dom instanceof HTMLElement)) return
    const r = dom.getBoundingClientRect()
    blocks.push({
      pos: offset,
      end: offset + node.nodeSize,
      top: r.top,
      bottom: r.bottom,
      mid: (r.top + r.bottom) / 2,
    })
  })
  if (blocks.length === 0) return null

  const cTop = container ? container.getBoundingClientRect().top : 0

  if (clientY < blocks[0].mid) {
    return { targetPos: blocks[0].pos, indicatorTop: blocks[0].top - cTop - 2 }
  }
  for (let i = 0; i < blocks.length - 1; i++) {
    if (clientY < blocks[i + 1].mid) {
      return {
        targetPos: blocks[i].end,
        indicatorTop: (blocks[i].bottom + blocks[i + 1].top) / 2 - cTop,
      }
    }
  }
  const last = blocks[blocks.length - 1]
  return { targetPos: last.end, indicatorTop: last.bottom - cTop + 2 }
}

/** Tạo nhãn ngắn gọn cho thẻ kéo để không kéo theo cả thẻ section quá dài che màn hình */
function getDragLabel(editor: Editor, pos: number, dom: HTMLElement | null): string {
  const node = editor.state.doc.nodeAt(pos)
  if (!node) return 'Khối nội dung'
  if (node.type.name === 'appraisalSection') {
    const title =
      dom?.querySelector<HTMLElement>('[data-selection-source]')?.dataset.selectionSource?.trim() ||
      dom?.querySelector('h3')?.textContent?.trim()
    return title || 'Khối thẩm định'
  }
  const text = node.textContent.trim().replace(/\s+/g, ' ')
  if (!text) return 'Khối nội dung'
  return text.length > 56 ? `${text.slice(0, 56)}…` : text
}

/** Giữ tương thích với `editorProps.handleDrop` của AppraisalEditor (kéo thả khối nay dùng pointer events trực tiếp) */
export function handleBlockDrop(_view: EditorView, _event: unknown): boolean {
  return false
}

/** Tay cầm kiểu Notion ở lề trái mỗi khối: "+" chèn khối mới bên dưới (mở menu "/"), "⋮⋮" kéo đổi thứ tự (cả khối AI lẫn khối người dùng) */
export function BlockHandle({ editor, containerRef }: BlockHandleProps) {
  const [hover, setHover] = useState<HoverBlock | null>(null)
  const [dropIndicatorTop, setDropIndicatorTop] = useState<number | null>(null)
  const [dragLabel, setDragLabel] = useState<string | null>(null)

  const dragRef = useRef<ActiveDrag | null>(null)
  const pillRef = useRef<HTMLDivElement | null>(null)
  const rafRef = useRef<number | null>(null)

  useEffect(() => {
    const container = containerRef.current
    if (!container) return
    const onMove = (ev: MouseEvent) => {
      if (dragRef.current) return
      const next = findBlockAt(editor, container, ev.clientY)
      setHover((prev) => (prev?.pos === next?.pos && prev?.top === next?.top ? prev : next))
    }
    const onLeave = () => {
      if (!dragRef.current) setHover(null)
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

  // Trong lúc kéo bằng pointer: tự động cuộn vùng chứa khi con trỏ gần mép trên/dưới, cập nhật thẻ preview & vạch thả
  useEffect(() => {
    if (dragLabel === null) return
    const container = containerRef.current
    const scrollEl = findScrollContainer(container)

    const updatePill = (x: number, y: number) => {
      if (pillRef.current) {
        pillRef.current.style.transform = `translate3d(${x + 14}px, ${y + 14}px, 0)`
      }
    }

    const updateIndicator = (clientY: number) => {
      const drag = dragRef.current
      if (!drag || editor.isDestroyed) {
        setDropIndicatorTop(null)
        return
      }
      const node = editor.state.doc.nodeAt(drag.fromPos)
      const target = computeDropTarget(editor.view, clientY, container)
      if (!node || !target || (target.targetPos >= drag.fromPos && target.targetPos <= drag.fromPos + node.nodeSize)) {
        setDropIndicatorTop(null)
        return
      }
      setDropIndicatorTop((prev) => (prev === target.indicatorTop ? prev : target.indicatorTop))
    }

    const finishDrag = (commit: boolean) => {
      const drag = dragRef.current
      dragRef.current = null

      if (rafRef.current !== null) {
        window.cancelAnimationFrame(rafRef.current)
        rafRef.current = null
      }
      if (drag?.domEl) {
        drag.domEl.style.opacity = ''
      }
      document.body.style.userSelect = ''
      document.body.style.cursor = ''
      setDropIndicatorTop(null)
      setDragLabel(null)
      setHover(null)

      if (!commit || !drag || editor.isDestroyed) return
      const { view } = editor
      const node = view.state.doc.nodeAt(drag.fromPos)
      const target = computeDropTarget(view, drag.y, container)
      if (!node || !target) return
      const end = drag.fromPos + node.nodeSize
      if (target.targetPos >= drag.fromPos && target.targetPos <= end) return

      const tr = view.state.tr.delete(drag.fromPos, end)
      tr.insert(target.targetPos > drag.fromPos ? target.targetPos - node.nodeSize : target.targetPos, node)
      view.dispatch(tr)
    }

    if (dragRef.current) {
      updatePill(dragRef.current.x, dragRef.current.y)
      updateIndicator(dragRef.current.y)
    }

    const onPointerMove = (ev: PointerEvent) => {
      if (!dragRef.current) return
      dragRef.current.x = ev.clientX
      dragRef.current.y = ev.clientY
      updatePill(ev.clientX, ev.clientY)
      updateIndicator(ev.clientY)
    }

    const onPointerUp = () => finishDrag(true)
    const onPointerCancel = () => finishDrag(false)
    const onKeyDown = (ev: KeyboardEvent) => {
      if (ev.key === 'Escape') finishDrag(false)
    }
    const onScroll = () => {
      if (dragRef.current) updateIndicator(dragRef.current.y)
    }

    let lastTime = performance.now()
    const tick = (now: number) => {
      const dtMs = Math.min(50, now - lastTime)
      lastTime = now
      const drag = dragRef.current
      if (drag && scrollEl) {
        const rect = scrollEl.getBoundingClientRect()
        let direction = 0
        let intensity = 0
        if (drag.y < rect.top + AUTO_SCROLL_EDGE_PX) {
          direction = -1
          intensity = Math.min(1, Math.max(0, (rect.top + AUTO_SCROLL_EDGE_PX - drag.y) / AUTO_SCROLL_EDGE_PX))
        } else if (drag.y > rect.bottom - AUTO_SCROLL_EDGE_PX) {
          direction = 1
          intensity = Math.min(1, Math.max(0, (drag.y - (rect.bottom - AUTO_SCROLL_EDGE_PX)) / AUTO_SCROLL_EDGE_PX))
        }
        if (direction !== 0) {
          const speed =
            AUTO_SCROLL_MIN_PX_PER_SEC +
            (AUTO_SCROLL_MAX_PX_PER_SEC - AUTO_SCROLL_MIN_PX_PER_SEC) * intensity * intensity
          const prevTop = scrollEl.scrollTop
          scrollEl.scrollTop += direction * speed * (dtMs / 1000)
          if (scrollEl.scrollTop !== prevTop) {
            updateIndicator(drag.y)
          }
        }
      }
      rafRef.current = window.requestAnimationFrame(tick)
    }

    window.addEventListener('pointermove', onPointerMove)
    window.addEventListener('pointerup', onPointerUp)
    window.addEventListener('pointercancel', onPointerCancel)
    window.addEventListener('keydown', onKeyDown)
    scrollEl?.addEventListener('scroll', onScroll, { passive: true })
    rafRef.current = window.requestAnimationFrame(tick)

    return () => {
      window.removeEventListener('pointermove', onPointerMove)
      window.removeEventListener('pointerup', onPointerUp)
      window.removeEventListener('pointercancel', onPointerCancel)
      window.removeEventListener('keydown', onKeyDown)
      scrollEl?.removeEventListener('scroll', onScroll)
      if (rafRef.current !== null) {
        window.cancelAnimationFrame(rafRef.current)
        rafRef.current = null
      }
      if (dragRef.current?.domEl) {
        dragRef.current.domEl.style.opacity = ''
      }
      dragRef.current = null
      document.body.style.userSelect = ''
      document.body.style.cursor = ''
    }
  }, [dragLabel, editor, containerRef])

  if (!hover && dropIndicatorTop === null && dragLabel === null) return null

  const insertBelow = () => {
    if (!hover) return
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

  const onGripPointerDown = (ev: ReactPointerEvent<HTMLButtonElement>) => {
    if (ev.button !== 0 || !hover) return
    const node = editor.state.doc.nodeAt(hover.pos)
    if (!node) return

    ev.preventDefault()
    ev.stopPropagation()

    const dom = editor.view.nodeDOM(hover.pos)
    const domEl = dom instanceof HTMLElement ? dom : null
    if (domEl) domEl.style.opacity = '0.45'

    document.body.style.userSelect = 'none'
    document.body.style.cursor = 'grabbing'

    dragRef.current = {
      fromPos: hover.pos,
      x: ev.clientX,
      y: ev.clientY,
      domEl,
    }
    setDragLabel(getDragLabel(editor, hover.pos, domEl))
  }

  return (
    <>
      {hover && dragLabel === null && (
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
            onPointerDown={onGripPointerDown}
            className="rounded p-1 text-muted hover:bg-surface hover:text-heading cursor-grab active:cursor-grabbing touch-none"
          >
            <GripVertical className="w-4 h-4" />
          </button>
        </div>
      )}
      {dropIndicatorTop !== null && (
        <div
          className="pointer-events-none absolute left-11 right-0 z-20 flex items-center appraisal-noprint"
          style={{ top: dropIndicatorTop - 2 }}
          contentEditable={false}
        >
          <span className="h-2.5 w-2.5 -ml-1.5 rounded-full bg-[#123A4D] ring-2 ring-white" />
          <span className="h-[2.5px] flex-1 rounded-full bg-[#123A4D]" />
        </div>
      )}
      {dragLabel !== null && (
        <div
          ref={pillRef}
          className="pointer-events-none fixed top-0 left-0 z-50 flex items-center gap-1.5 max-w-[280px] rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-[13px] font-semibold text-slate-900 shadow-lg appraisal-noprint"
          style={{ willChange: 'transform' }}
          contentEditable={false}
        >
          <GripVertical className="w-3.5 h-3.5 shrink-0 text-slate-400" />
          <span className="truncate">{dragLabel}</span>
        </div>
      )}
    </>
  )
}
