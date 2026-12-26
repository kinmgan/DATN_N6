import { TextSelection } from '@tiptap/pm/state'
import type { Editor } from '@tiptap/react'
import { Bold, Heading2, Heading3, Italic, List, ListOrdered, Quote, Underline } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'

interface BubblePos {
  top: number
  left: number
}

const MENU_HEIGHT = 40
const FALLBACK_MENU_WIDTH = 300
const GAP = 10

function getSelectionRect(editor: Editor): DOMRect | null {
  const domSelection = window.getSelection()
  if (domSelection && domSelection.rangeCount > 0 && !domSelection.isCollapsed) {
    const range = domSelection.getRangeAt(0)
    const rect = range.getBoundingClientRect()
    if (rect.width > 0 || rect.height > 0) {
      return rect
    }
  }
  const { from, to } = editor.state.selection
  const start = editor.view.coordsAtPos(from)
  const end = editor.view.coordsAtPos(to)
  const left = Math.min(start.left, end.left)
  const right = Math.max(start.right, end.right)
  const top = Math.min(start.top, end.top)
  const bottom = Math.max(start.bottom, end.bottom)
  return new DOMRect(left, top, Math.max(1, right - left), Math.max(1, bottom - top))
}

function computePosition(editor: Editor, menuWidth: number): BubblePos | null {
  if (editor.isDestroyed || !editor.isEditable || !editor.isFocused) return null
  const { selection } = editor.state
  if (selection.empty || !(selection instanceof TextSelection)) return null
  if (!editor.state.doc.textBetween(selection.from, selection.to, ' ').trim()) return null

  const rect = getSelectionRect(editor)
  if (!rect) return null

  const centerX = rect.left + rect.width / 2
  const maxLeft = Math.max(8, window.innerWidth - menuWidth - 8)
  const left = Math.min(Math.max(8, centerX - menuWidth / 2), maxLeft)

  // Ưu tiên đặt phía trên đoạn chọn để không đè lên nút "Hỏi về đoạn này" (mặc định nằm phía dưới)
  const above = rect.top - MENU_HEIGHT - GAP
  const top = above >= 8 ? above : Math.min(window.innerHeight - MENU_HEIGHT - 8, rect.bottom + GAP)
  return { top, left }
}

/** Thanh công cụ định dạng nổi kiểu Notion, chỉ xuất hiện khi bôi đen văn bản có thể sửa */
export function BubbleToolbar({ editor }: { editor: Editor }) {
  const menuRef = useRef<HTMLDivElement>(null)
  const [pos, setPos] = useState<BubblePos | null>(null)
  const [, setTick] = useState(0)

  useEffect(() => {
    const update = () => {
      const width = menuRef.current?.offsetWidth || FALLBACK_MENU_WIDTH
      setPos(computePosition(editor, width))
      setTick((n) => n + 1)
    }

    const hide = () => setPos(null)

    editor.on('selectionUpdate', update)
    editor.on('transaction', update)
    editor.on('blur', hide)
    window.addEventListener('scroll', update, true)
    window.addEventListener('resize', update)

    return () => {
      editor.off('selectionUpdate', update)
      editor.off('transaction', update)
      editor.off('blur', hide)
      window.removeEventListener('scroll', update, true)
      window.removeEventListener('resize', update)
    }
  }, [editor])

  if (!pos) return null

  const btn = (active: boolean) =>
    `rounded-md p-1.5 transition-colors cursor-pointer ${
      active
        ? 'bg-[#123A4D] text-white'
        : 'text-slate-600 hover:bg-slate-100 hover:text-slate-900'
    }`

  const keepFocus = (e: React.MouseEvent) => e.preventDefault()

  return (
    <div
      ref={menuRef}
      role="toolbar"
      aria-label="Định dạng văn bản"
      style={{ position: 'fixed', top: pos.top, left: pos.left }}
      onMouseDown={keepFocus}
      className="z-40 flex items-center gap-0.5 rounded-xl border border-slate-200/90 bg-white/95 backdrop-blur px-1.5 py-1 shadow-[0_6px_20px_rgba(15,23,42,0.12)] appraisal-noprint"
    >
      <button type="button" title="Đậm (Ctrl+B)" className={btn(editor.isActive('bold'))} onClick={() => editor.chain().focus().toggleBold().run()}><Bold className="w-3.5 h-3.5" /></button>
      <button type="button" title="Nghiêng (Ctrl+I)" className={btn(editor.isActive('italic'))} onClick={() => editor.chain().focus().toggleItalic().run()}><Italic className="w-3.5 h-3.5" /></button>
      <button type="button" title="Gạch chân (Ctrl+U)" className={btn(editor.isActive('underline'))} onClick={() => editor.chain().focus().toggleUnderline().run()}><Underline className="w-3.5 h-3.5" /></button>
      <span className="mx-1 h-4 w-px bg-slate-200" />
      <button type="button" title="Tiêu đề 2" className={btn(editor.isActive('heading', { level: 2 }))} onClick={() => editor.chain().focus().toggleHeading({ level: 2 }).run()}><Heading2 className="w-3.5 h-3.5" /></button>
      <button type="button" title="Tiêu đề 3" className={btn(editor.isActive('heading', { level: 3 }))} onClick={() => editor.chain().focus().toggleHeading({ level: 3 }).run()}><Heading3 className="w-3.5 h-3.5" /></button>
      <button type="button" title="Danh sách" className={btn(editor.isActive('bulletList'))} onClick={() => editor.chain().focus().toggleBulletList().run()}><List className="w-3.5 h-3.5" /></button>
      <button type="button" title="Danh sách số" className={btn(editor.isActive('orderedList'))} onClick={() => editor.chain().focus().toggleOrderedList().run()}><ListOrdered className="w-3.5 h-3.5" /></button>
      <button type="button" title="Trích dẫn" className={btn(editor.isActive('blockquote'))} onClick={() => editor.chain().focus().toggleBlockquote().run()}><Quote className="w-3.5 h-3.5" /></button>
    </div>
  )
}
