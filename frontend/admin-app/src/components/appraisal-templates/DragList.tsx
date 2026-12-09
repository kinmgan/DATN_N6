import { GripVertical } from 'lucide-react'
import { type DragEvent, type ReactNode, useState } from 'react'

interface DragListProps<T> {
  items: T[]
  getId: (item: T) => string
  /** Nhận danh sách id theo thứ tự mới sau khi thả */
  onReorder: (ids: string[]) => void
  /** `handle` là tay cầm kéo; trả về null cho mục không cho kéo thì bỏ qua tay cầm */
  renderItem: (item: T, handle: ReactNode) => ReactNode
  /** Mục không cho kéo (vẫn là đích thả) */
  isLocked?: (item: T) => boolean
  className?: string
  itemClassName?: string
}

interface OverState {
  id: string
  after: boolean
}

/** Danh sách kéo thả thứ tự (HTML5 drag and drop). Mỗi danh sách chỉ nhận mục của chính nó nên lồng nhau được */
export function DragList<T>({ items, getId, onReorder, renderItem, isLocked, className, itemClassName }: DragListProps<T>) {
  const [dragId, setDragId] = useState<string | null>(null)
  const [over, setOver] = useState<OverState | null>(null)

  const reset = () => {
    setDragId(null)
    setOver(null)
  }

  const onDragOver = (ev: DragEvent<HTMLDivElement>, id: string) => {
    if (dragId === null) return
    ev.preventDefault()
    ev.stopPropagation()
    if (id === dragId) {
      setOver(null)
      return
    }
    const rect = ev.currentTarget.getBoundingClientRect()
    const after = ev.clientY > rect.top + rect.height / 2
    setOver((prev) => (prev?.id === id && prev.after === after ? prev : { id, after }))
  }

  const onDrop = (ev: DragEvent<HTMLDivElement>) => {
    if (dragId === null) return
    ev.preventDefault()
    ev.stopPropagation()
    if (over) {
      const ids = items.map(getId).filter((id) => id !== dragId)
      const at = ids.indexOf(over.id) + (over.after ? 1 : 0)
      ids.splice(at, 0, dragId)
      if (ids.some((id, i) => id !== getId(items[i]))) onReorder(ids)
    }
    reset()
  }

  return (
    <div className={className}>
      {items.map((item) => {
        const id = getId(item)
        const indicator =
          over?.id === id
            ? over.after
              ? 'shadow-[inset_0_-2px_0_0_var(--color-brand)]'
              : 'shadow-[inset_0_2px_0_0_var(--color-brand)]'
            : ''
        const handle = isLocked?.(item) ? null : (
          <button
            type="button"
            title="Kéo để đổi thứ tự"
            aria-label="Kéo để đổi thứ tự"
            draggable
            onDragStart={(ev) => {
              const row = ev.currentTarget.closest('[data-drag-item]')
              if (row instanceof HTMLElement) ev.dataTransfer.setDragImage(row, 16, 16)
              ev.dataTransfer.effectAllowed = 'move'
              ev.dataTransfer.setData('text/plain', id)
              ev.stopPropagation()
              setDragId(id)
            }}
            onDragEnd={reset}
            className="p-1 rounded-md text-muted hover:text-heading hover:bg-surface cursor-grab active:cursor-grabbing"
          >
            <GripVertical className="w-4 h-4" />
          </button>
        )
        return (
          <div
            key={id}
            data-drag-item
            onDragOver={(ev) => onDragOver(ev, id)}
            onDrop={onDrop}
            className={`${itemClassName ?? ''} ${indicator} ${dragId === id ? 'opacity-40' : ''}`}
          >
            {renderItem(item, handle)}
          </div>
        )
      })}
    </div>
  )
}
