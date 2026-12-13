import type { AppraisalDoc, AppraisalDocNode, AppraisalSavePageOut } from '@shared/index'
import { EditorContent, useEditor } from '@tiptap/react'
import { Bold, Heading2, Heading3, Italic, List, ListOrdered, Minus, Quote, Underline } from 'lucide-react'
import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { ConflictBanner } from './ConflictBanner'
import { type ConflictItem, toConflictItem } from './appraisalUtils'
import { BlockHandle, handleBlockDrop } from './editor/BlockHandle'
import { SlashMenu, isSlashMenuActive } from './editor/SlashMenu'
import { buildAppraisalExtensions } from './editor/extensions'

export type SaveState = 'saved' | 'dirty' | 'saving' | 'error'

interface AppraisalEditorProps {
  initialDoc: AppraisalDoc
  readOnly: boolean
  /** Lưu doc; trả kết quả hợp nhất từ server */
  onSave: (doc: AppraisalDoc) => Promise<AppraisalSavePageOut>
  onSaveStateChange: (state: SaveState, message?: string) => void
}

const AUTOSAVE_MS = 1500

interface ConflictAttr {
  content: AppraisalDocNode
}

function collectConflicts(doc: AppraisalDoc, ids: string[]): ConflictItem[] {
  const out: ConflictItem[] = []
  for (const node of doc.content) {
    const blockId = node.attrs?.blockId as string | undefined
    const conflict = node.attrs?.conflict as ConflictAttr | null | undefined
    if (blockId && conflict && (ids.length === 0 || ids.includes(blockId))) {
      out.push(toConflictItem(blockId, node, conflict.content))
    }
  }
  return out
}

/** Bộ soạn thảo TipTap của trang thẩm định; tự lưu sau khi ngừng gõ và hợp nhất kết quả server trả về */
export function AppraisalEditor({ initialDoc, readOnly, onSave, onSaveStateChange }: AppraisalEditorProps) {
  const extensions = useMemo(() => buildAppraisalExtensions(), [])
  const [conflicts, setConflicts] = useState<ConflictItem[]>(() => collectConflicts(initialDoc, []))
  const timer = useRef<number | null>(null)
  const savingRef = useRef(false)
  const dirtyRef = useRef(false)
  const containerRef = useRef<HTMLDivElement>(null)

  const editor = useEditor({
    extensions,
    content: initialDoc,
    editable: !readOnly,
    editorProps: {
      attributes: { class: 'appraisal-prose focus:outline-none' },
      handleDrop: (view, event) => handleBlockDrop(view, event),
    },
  })

  const onSaveRef = useRef(onSave)
  const onStateRef = useRef(onSaveStateChange)
  useEffect(() => {
    onSaveRef.current = onSave
    onStateRef.current = onSaveStateChange
  })

  const flushRef = useRef<() => Promise<void>>(async () => {})
  const schedule = useCallback(() => {
    if (timer.current) window.clearTimeout(timer.current)
    timer.current = window.setTimeout(() => {
      timer.current = null
      void flushRef.current()
    }, AUTOSAVE_MS)
  }, [])

  useEffect(() => {
    flushRef.current = async () => {
      if (!editor || savingRef.current || !dirtyRef.current) return
      // Đang chọn khối bằng menu "/": hoãn lưu để không nạp lại doc làm menu biến mất
      if (isSlashMenuActive(editor)) {
        schedule()
        return
      }
      savingRef.current = true
      dirtyRef.current = false
      onStateRef.current('saving')
      try {
        const result = await onSaveRef.current(editor.getJSON() as AppraisalDoc)
        if (dirtyRef.current) {
          // Người dùng gõ tiếp trong lúc lưu: lưu lại lần sau, chưa ghi đè nội dung đang gõ
          onStateRef.current('dirty')
        } else {
          // Chỉ nạp lại khi bản hợp nhất khác thực sự với nội dung đang soạn (tránh giật màn hình và mất vị trí con trỏ)
          const current = editor.getJSON()
          if (JSON.stringify(current) !== JSON.stringify(result.doc)) {
            const { from, to } = editor.state.selection
            editor.commands.setContent(result.doc, { emitUpdate: false })
            const max = editor.state.doc.content.size
            try {
              editor.commands.setTextSelection({ from: Math.min(from, max), to: Math.min(to, max) })
            } catch {
              // Vị trí cũ không còn hợp lệ: giữ con trỏ mặc định
            }
          }
          setConflicts(collectConflicts(result.doc, result.conflict_block_ids))
          onStateRef.current('saved')
        }
      } catch (error) {
        dirtyRef.current = true
        onStateRef.current('error', error instanceof Error ? error.message : undefined)
      } finally {
        savingRef.current = false
        if (dirtyRef.current && !timer.current) schedule()
      }
    }
  }, [editor, schedule])

  useEffect(() => {
    if (!editor) return
    const onUpdate = () => {
      dirtyRef.current = true
      onStateRef.current('dirty')
      schedule()
    }
    editor.on('update', onUpdate)
    return () => {
      editor.off('update', onUpdate)
    }
  }, [editor, schedule])

  // Lưu nốt khi rời trang
  useEffect(
    () => () => {
      if (timer.current) window.clearTimeout(timer.current)
      if (dirtyRef.current) void flushRef.current()
    },
    [],
  )

  const resolve = (blockId: string, useTheirs: boolean) => {
    if (!editor) return
    const json = editor.getJSON() as AppraisalDoc
    const next = json.content.map((node) => {
      if (node.attrs?.blockId !== blockId) return node
      const conflict = node.attrs?.conflict as ConflictAttr | null
      const attrs = { ...node.attrs, conflict: null }
      if (useTheirs && conflict) {
        return { ...conflict.content, attrs: { ...conflict.content.attrs, blockId, hidden: node.attrs?.hidden ?? false, conflict: null } }
      }
      return { ...node, attrs }
    })
    editor.commands.setContent({ type: 'doc', content: next }, { emitUpdate: true })
    setConflicts((prev) => prev.filter((c) => c.blockId !== blockId))
  }

  if (!editor) return null

  /** Bấm vùng trống dưới cùng: đảm bảo có một đoạn trống ở cuối để viết tiếp */
  const focusEnd = () => {
    const last = editor.state.doc.lastChild
    if (last && last.type.name === 'paragraph' && last.content.size === 0) {
      editor.commands.focus('end')
      return
    }
    editor.chain().insertContentAt(editor.state.doc.content.size, { type: 'paragraph' }).focus('end').run()
  }

  const btn = (active: boolean) =>
    `rounded-md p-1.5 cursor-pointer ${active ? 'bg-brand text-brand-foreground' : 'text-muted hover:bg-surface hover:text-heading'}`

  return (
    <div className="space-y-3">
      <ConflictBanner items={conflicts} onKeepMine={(id) => resolve(id, false)} onUseTheirs={(id) => resolve(id, true)} />
      {!readOnly && (
        <div className="sticky top-0 z-10 flex flex-wrap items-center gap-1 border-b border-line bg-surface-elevated/95 backdrop-blur px-1 py-1.5 appraisal-noprint">
          <button type="button" title="Đậm" className={btn(editor.isActive('bold'))} onClick={() => editor.chain().focus().toggleBold().run()}><Bold className="w-4 h-4" /></button>
          <button type="button" title="Nghiêng" className={btn(editor.isActive('italic'))} onClick={() => editor.chain().focus().toggleItalic().run()}><Italic className="w-4 h-4" /></button>
          <button type="button" title="Gạch chân" className={btn(editor.isActive('underline'))} onClick={() => editor.chain().focus().toggleUnderline().run()}><Underline className="w-4 h-4" /></button>
          <span className="mx-1 h-4 w-px bg-line" />
          <button type="button" title="Tiêu đề 2" className={btn(editor.isActive('heading', { level: 2 }))} onClick={() => editor.chain().focus().toggleHeading({ level: 2 }).run()}><Heading2 className="w-4 h-4" /></button>
          <button type="button" title="Tiêu đề 3" className={btn(editor.isActive('heading', { level: 3 }))} onClick={() => editor.chain().focus().toggleHeading({ level: 3 }).run()}><Heading3 className="w-4 h-4" /></button>
          <button type="button" title="Danh sách" className={btn(editor.isActive('bulletList'))} onClick={() => editor.chain().focus().toggleBulletList().run()}><List className="w-4 h-4" /></button>
          <button type="button" title="Danh sách số" className={btn(editor.isActive('orderedList'))} onClick={() => editor.chain().focus().toggleOrderedList().run()}><ListOrdered className="w-4 h-4" /></button>
          <button type="button" title="Trích dẫn" className={btn(editor.isActive('blockquote'))} onClick={() => editor.chain().focus().toggleBlockquote().run()}><Quote className="w-4 h-4" /></button>
          <button type="button" title="Đường kẻ" className={btn(false)} onClick={() => editor.chain().focus().setHorizontalRule().run()}><Minus className="w-4 h-4" /></button>
        </div>
      )}
      <div ref={containerRef} className={`relative ${readOnly ? '' : 'pl-14'}`}>
        <EditorContent editor={editor} />
        {!readOnly && (
          <>
            <BlockHandle editor={editor} containerRef={containerRef} />
            <div
              className="h-24 cursor-text appraisal-noprint"
              title="Bấm để viết tiếp"
              onClick={focusEnd}
            />
          </>
        )}
      </div>
      {!readOnly && <SlashMenu editor={editor} />}
    </div>
  )
}
