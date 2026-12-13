import type { ChainedCommands, Editor } from '@tiptap/react'
import { Heading2, Heading3, List, ListOrdered, Minus, Pilcrow, Quote } from 'lucide-react'
import { type ComponentType, useEffect, useMemo, useRef, useState } from 'react'

interface SlashItem {
  key: string
  label: string
  hint: string
  keywords: string
  icon: ComponentType<{ className?: string }>
  apply: (chain: ChainedCommands, blockId: string | null) => ChainedCommands
}

/** Đúng bộ khối người dùng mà backend cho phép (mục 0.9 của kế hoạch) */
const ITEMS: SlashItem[] = [
  { key: 'paragraph', label: 'Đoạn văn', hint: 'Văn bản thường', keywords: 'doan van text paragraph', icon: Pilcrow, apply: (c) => c },
  {
    key: 'h2',
    label: 'Tiêu đề 2',
    hint: 'Tiêu đề lớn',
    keywords: 'tieu de heading h2',
    icon: Heading2,
    apply: (c, blockId) => c.setNode('heading', { level: 2, blockId }),
  },
  {
    key: 'h3',
    label: 'Tiêu đề 3',
    hint: 'Tiêu đề nhỏ',
    keywords: 'tieu de heading h3',
    icon: Heading3,
    apply: (c, blockId) => c.setNode('heading', { level: 3, blockId }),
  },
  { key: 'bullet', label: 'Danh sách', hint: 'Danh sách dấu chấm', keywords: 'danh sach bullet list', icon: List, apply: (c) => c.toggleBulletList() },
  { key: 'ordered', label: 'Danh sách số', hint: 'Danh sách đánh số', keywords: 'danh sach so number ordered', icon: ListOrdered, apply: (c) => c.toggleOrderedList() },
  { key: 'quote', label: 'Trích dẫn', hint: 'Đoạn trích dẫn', keywords: 'trich dan quote', icon: Quote, apply: (c) => c.toggleBlockquote() },
  { key: 'hr', label: 'Đường kẻ', hint: 'Ngăn cách các phần', keywords: 'duong ke divider hr line', icon: Minus, apply: (c) => c.setHorizontalRule() },
]

function normalize(text: string): string {
  return text.normalize('NFD').replace(/[̀-ͯ]/g, '').replace(/đ/g, 'd').toLowerCase()
}

interface SlashState {
  from: number
  to: number
  query: string
  left: number
  top: number
  bottom: number
}

/** Đoạn cấp cao nhất chỉ chứa "/từ-khóa" ở vị trí con trỏ thì mở menu */
function readSlashState(editor: Editor): SlashState | null {
  const { selection } = editor.state
  if (!selection.empty || !editor.isEditable) return null
  const $from = selection.$from
  if ($from.depth !== 1 || $from.parent.type.name !== 'paragraph') return null
  const match = /^\/(\S*)$/.exec($from.parent.textContent)
  if (!match) return null
  const coords = editor.view.coordsAtPos(selection.from)
  return { from: $from.start(), to: $from.end(), query: match[1], left: coords.left, top: coords.top, bottom: coords.bottom }
}

/** Menu "/" đang mở: autosave phải chờ, nếu không bản hợp nhất từ server sẽ nạp lại doc và đóng menu */
export function isSlashMenuActive(editor: Editor): boolean {
  return readSlashState(editor) !== null
}

/** Menu "/" chọn loại khối, kiểu Notion */
export function SlashMenu({ editor }: { editor: Editor }) {
  const [state, setState] = useState<SlashState | null>(null)
  const [picked, setPicked] = useState({ query: '', index: 0 })
  /** Đoạn "/..." đang mở menu gần nhất; nếu người dùng bỏ đi không chọn gì thì xóa dấu "/" thừa */
  const lastSlash = useRef<{ from: number; to: number } | null>(null)

  useEffect(() => {
    const removeStray = () => {
      const last = lastSlash.current
      lastSlash.current = null
      if (!last || editor.isDestroyed) return
      const { doc } = editor.state
      if (last.to > doc.content.size) return
      if (!/^\/\S*$/.test(doc.textBetween(last.from, last.to))) return
      const $pos = doc.resolve(last.from)
      if ($pos.depth !== 1 || $pos.parent.type.name !== 'paragraph' || $pos.parent.content.size !== last.to - last.from) return
      editor.view.dispatch(editor.state.tr.delete(last.from, last.to))
    }
    const refresh = () => {
      const next = readSlashState(editor)
      if (!next) {
        setState(null)
        // Không gọi dispatch ngay trong lúc đang xử lý transaction
        if (lastSlash.current) queueMicrotask(removeStray)
        return
      }
      lastSlash.current = { from: next.from, to: next.to }
      setState(next)
    }
    const onBlur = () => {
      setState(null)
      removeStray()
    }
    editor.on('transaction', refresh)
    editor.on('blur', onBlur)
    return () => {
      editor.off('transaction', refresh)
      editor.off('blur', onBlur)
    }
  }, [editor])

  const items = useMemo(() => {
    if (!state) return []
    const q = normalize(state.query)
    return ITEMS.filter((it) => !q || normalize(`${it.label} ${it.keywords}`).includes(q))
  }, [state])

  // Chỉ số chọn gắn với từ khóa; đổi từ khóa thì quay về mục đầu
  const index = picked.query === (state?.query ?? '') ? picked.index : 0

  const run = (item: SlashItem) => {
    if (!state) return
    lastSlash.current = null
    const blockId = (editor.state.selection.$from.parent.attrs.blockId as string | null) ?? null
    const chain = editor.chain().focus().deleteRange({ from: state.from, to: state.to })
    item.apply(chain, blockId).run()
    setState(null)
  }

  // Bàn phím: bắt ở pha capture để ProseMirror không xử lý Enter/mũi tên khi menu đang mở
  const latest = useRef({ state, items, index, run })
  useEffect(() => {
    latest.current = { state, items, index, run }
  })
  const open = state !== null && items.length > 0
  useEffect(() => {
    if (!open) return
    const dom = editor.view.dom
    const onKeyDown = (ev: KeyboardEvent) => {
      const { items: list, index: current, state: s, run: exec } = latest.current
      if (!s || list.length === 0) return
      if (ev.key === 'ArrowDown' || ev.key === 'ArrowUp') {
        ev.preventDefault()
        ev.stopPropagation()
        const step = ev.key === 'ArrowDown' ? 1 : -1
        setPicked({ query: s.query, index: (current + step + list.length) % list.length })
      } else if (ev.key === 'Enter' || ev.key === 'Tab') {
        ev.preventDefault()
        ev.stopPropagation()
        exec(list[Math.min(current, list.length - 1)])
      } else if (ev.key === 'Escape') {
        ev.preventDefault()
        ev.stopPropagation()
        // Esc: bỏ menu và xóa luôn "/..." đã gõ
        editor.chain().focus().deleteRange({ from: s.from, to: s.to }).run()
        lastSlash.current = null
        setState(null)
      }
    }
    dom.addEventListener('keydown', onKeyDown, true)
    return () => dom.removeEventListener('keydown', onKeyDown, true)
  }, [editor, open])

  if (!state || !open) return null

  const MENU_WIDTH = 256
  const flipUp = state.bottom + 300 > window.innerHeight
  const style = {
    left: Math.max(8, Math.min(state.left, window.innerWidth - MENU_WIDTH - 8)),
    ...(flipUp ? { bottom: window.innerHeight - state.top + 6 } : { top: state.bottom + 6 }),
  }

  return (
    <div
      className="fixed z-50 w-64 max-h-72 overflow-y-auto rounded-xl border border-line bg-surface-elevated p-1 shadow-xl appraisal-noprint"
      style={style}
    >
      <div className="px-2 py-1 text-[11px] font-medium text-muted">Chèn khối</div>
      {items.map((item, i) => {
        const Icon = item.icon
        return (
          <button
            key={item.key}
            type="button"
            onMouseDown={(ev) => {
              ev.preventDefault()
              run(item)
            }}
            onMouseEnter={() => setPicked({ query: state.query, index: i })}
            className={`flex w-full items-center gap-2.5 rounded-lg px-2 py-1.5 text-left cursor-pointer ${
              i === index ? 'bg-surface' : ''
            }`}
          >
            <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-md border border-line bg-surface-elevated text-muted">
              <Icon className="w-4 h-4" />
            </span>
            <span className="min-w-0">
              <span className="block text-sm text-heading">{item.label}</span>
              <span className="block text-xs text-muted">{item.hint}</span>
            </span>
          </button>
        )
      })}
    </div>
  )
}
