import type {
  AppraisalConflict,
  AppraisalConflictChoice,
  AppraisalConflictResolution,
  AppraisalDoc,
  AppraisalDocNode,
  AppraisalSavePageOut,
} from '@shared/index'
import type { Node as ProseMirrorNode } from '@tiptap/pm/model'
import { EditorContent, useEditor } from '@tiptap/react'
import { Bold, Heading2, Heading3, Italic, List, ListOrdered, Loader2, Minus, Quote, Save, Underline } from 'lucide-react'
import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { getErrorMessage } from '@/lib/api-client'
import { clearAppraisalDraft, readAppraisalDraft, writeAppraisalDraft } from '@/lib/appraisalDraft'
import { ConflictDialog } from './ConflictDialog'
import { formatDateTime } from './appraisalUtils'
import { BlockHandle, handleBlockDrop } from './editor/BlockHandle'
import { SlashMenu } from './editor/SlashMenu'
import { buildAppraisalExtensions } from './editor/extensions'

/** Lệnh chèn đoạn văn hoặc cấu trúc TipTap ngay sau khối AI của một section */
export interface AppraisalInsertRequest {
  id: number
  sectionId: string
  paragraphs?: string[]
  nodes?: AppraisalDocNode[]
  focusAfter?: boolean
}

interface AppraisalEditorProps {
  /** Nội dung và số phiên bản của cùng một lần tải trang */
  serverDoc: AppraisalDoc
  serverVersion: number
  readOnly: boolean
  draftKey: string
  userId: string
  /** Lưu doc được soạn từ `baseVersion`; trả kết quả hợp nhất, hoặc danh sách xung đột khi chưa lưu được */
  onSave: (
    baseVersion: number,
    doc: AppraisalDoc,
    resolution?: AppraisalConflictResolution,
  ) => Promise<AppraisalSavePageOut>
  insertRequest?: AppraisalInsertRequest | null
  /** Đã xử lý xong `insertRequest` (để trang xóa lệnh, tránh chèn lại khi editor được tạo lại) */
  onInsertHandled?: (inserted: boolean) => void
}

const DRAFT_DELAY_MS = 500

interface PendingConflicts {
  /** Phiên bản trên server mà người dùng đang so sánh */
  version: number
  items: AppraisalConflict[]
}

/** Nội dung bỏ các đoạn trống ở cuối: TipTap tự thêm đoạn trống khi bấm vào trang, không tính là chỉnh sửa */
function significantContent(doc: ProseMirrorNode) {
  let count = doc.childCount
  while (count > 0 && doc.child(count - 1).type.name === 'paragraph' && doc.child(count - 1).content.size === 0) count--
  let size = 0
  for (let i = 0; i < count; i++) size += doc.child(i).nodeSize
  return doc.content.cut(0, size)
}

/**
 * Bộ soạn thảo TipTap của trang thẩm định. Chỉ lưu lên server khi bấm "Lưu" hoặc Ctrl+S; phần chưa lưu giữ làm bản nháp
 * trong trình duyệt. `baseVersion` luôn là phiên bản của nội dung đang nằm trong editor, chỉ đổi cùng lúc với nội dung:
 * gửi số phiên bản mới kèm nội dung cũ sẽ khiến server hiểu nhầm là người dùng xóa bài của đồng nghiệp.
 */
export function AppraisalEditor({ serverDoc, serverVersion, readOnly, draftKey, userId, onSave, insertRequest, onInsertHandled }: AppraisalEditorProps) {
  const extensions = useMemo(() => buildAppraisalExtensions(), [])
  const [draft] = useState(() => (readOnly ? null : readAppraisalDraft(draftKey)))
  const [restoredAt, setRestoredAt] = useState<string | null>(draft?.savedAt ?? null)
  const [dirty, setDirty] = useState(draft !== null)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [pending, setPending] = useState<PendingConflicts | null>(null)
  const dirtyRef = useRef(draft !== null)
  const savingRef = useRef(false)
  const pendingRef = useRef<PendingConflicts | null>(null)
  /** Lựa chọn đã có trong lần lưu đang dở: server chỉ hỏi lại đoạn vừa bị đổi thêm */
  const choicesRef = useRef<Record<string, AppraisalConflictChoice>>({})
  const baseVersionRef = useRef(draft?.baseVersion ?? serverVersion)
  /** Nội dung đã lưu tương ứng `baseVersion`; null khi không biết (bản nháp soạn từ phiên bản cũ hơn) */
  const savedDocRef = useRef<ProseMirrorNode | null>(null)
  const draftTimer = useRef<number | null>(null)
  const containerRef = useRef<HTMLDivElement>(null)

  const editor = useEditor({
    extensions,
    content: draft?.doc ?? serverDoc,
    editable: !readOnly,
    editorProps: {
      attributes: { class: 'appraisal-prose focus:outline-none' },
      handleDrop: (view, event) => handleBlockDrop(view, event),
    },
  })

  const markDirty = useCallback((value: boolean) => {
    dirtyRef.current = value
    setDirty(value)
  }, [])

  /** Nạp nội dung của server cùng số phiên bản của nó; giữ nguyên editor nếu nội dung không khác */
  const loadServerDoc = useCallback(
    (doc: AppraisalDoc, version: number) => {
      if (!editor || editor.isDestroyed) return
      if (!editor.schema.nodeFromJSON(doc).eq(editor.state.doc)) {
        const { from, to } = editor.state.selection
        editor.chain().setMeta('addToHistory', false).setContent(doc, { emitUpdate: false }).run()
        const max = editor.state.doc.content.size
        editor.commands.setTextSelection({ from: Math.min(from, max), to: Math.min(to, max) })
      }
      baseVersionRef.current = version
      savedDocRef.current = editor.state.doc
    },
    [editor],
  )

  // "Đưa vào tờ trình": chèn sau khối AI của section (không có khối đó trên trang thì bỏ qua). Thay đổi đi qua
  // luồng cập nhật thường nên trang chuyển sang "chưa lưu" và được giữ làm bản nháp như khi gõ tay.
  const handledInsert = useRef<number | null>(null)
  useEffect(() => {
    if (!editor || editor.isDestroyed || readOnly || !insertRequest || handledInsert.current === insertRequest.id) return
    handledInsert.current = insertRequest.id
    let pos: number | null = null
    editor.state.doc.forEach((node, offset) => {
      if (node.type.name === 'appraisalSection' && node.attrs.sectionId === insertRequest.sectionId) {
        pos = offset + node.nodeSize
      }
    })
    if (pos !== null) {
      const nodes =
        insertRequest.nodes ??
        (insertRequest.paragraphs ?? []).map((text) => ({ type: 'paragraph', content: [{ type: 'text', text }] }))
      const chain = editor.chain().insertContentAt(pos, nodes)
      if (insertRequest.focusAfter) {
        chain.focus(pos + 1)
      }
      chain.run()
    }
    onInsertHandled?.(pos !== null)
  }, [editor, readOnly, insertRequest, onInsertHandled])

  // Mốc để biết có thay đổi hay chưa
  const initialServer = useRef({ doc: serverDoc, version: serverVersion })
  useEffect(() => {
    if (!editor || savedDocRef.current) return
    const { doc, version } = initialServer.current
    if (!draft) savedDocRef.current = editor.state.doc
    else if (draft.baseVersion === version) savedDocRef.current = editor.schema.nodeFromJSON(doc)
  }, [editor, draft])

  // Trang được tải lại và có phiên bản mới hơn: chỉ nạp khi không có gì chưa lưu
  useEffect(() => {
    if (dirtyRef.current || savingRef.current || serverVersion <= baseVersionRef.current) return
    loadServerDoc(serverDoc, serverVersion)
  }, [serverDoc, serverVersion, loadServerDoc])

  const flushDraft = useCallback(() => {
    if (draftTimer.current) window.clearTimeout(draftTimer.current)
    draftTimer.current = null
    if (!editor || !dirtyRef.current) return
    writeAppraisalDraft(draftKey, {
      baseVersion: baseVersionRef.current,
      doc: editor.getJSON() as AppraisalDoc,
      savedAt: new Date().toISOString(),
    })
  }, [editor, draftKey])

  useEffect(() => {
    if (!editor) return
    const onUpdate = () => {
      const saved = savedDocRef.current
      const changed = !saved || !significantContent(saved).eq(significantContent(editor.state.doc))
      markDirty(changed)
      if (draftTimer.current) window.clearTimeout(draftTimer.current)
      draftTimer.current = null
      if (changed) draftTimer.current = window.setTimeout(flushDraft, DRAFT_DELAY_MS)
      else clearAppraisalDraft(draftKey)
    }
    editor.on('update', onUpdate)
    return () => {
      editor.off('update', onUpdate)
      // Rời trang khi chưa lưu: ghi nốt bản nháp
      if (draftTimer.current) flushDraft()
    }
  }, [editor, draftKey, flushDraft, markDirty])

  const showConflicts = useCallback((value: PendingConflicts | null) => {
    pendingRef.current = value
    setPending(value)
    if (!value) choicesRef.current = {}
  }, [])

  const save = useCallback(async (resolution?: AppraisalConflictResolution) => {
    if (!editor || readOnly || savingRef.current || !dirtyRef.current) return
    if (pendingRef.current && !resolution) return // đang chọn bản trong hộp thoại
    const hadFocus = editor.isFocused
    flushDraft()
    savingRef.current = true
    setSaving(true)
    setError(null)
    editor.setEditable(false, false)
    try {
      const result = await onSave(baseVersionRef.current, editor.getJSON() as AppraisalDoc, resolution)
      if (!result.saved) {
        // Chưa ghi gì: giữ nguyên nội dung, số phiên bản gốc và bản nháp, chờ người dùng chọn
        showConflicts({ version: result.version_no, items: result.conflicts })
        return
      }
      showConflicts(null)
      clearAppraisalDraft(draftKey)
      loadServerDoc(result.doc, result.version_no)
      markDirty(false)
      setRestoredAt(null)
    } catch (e) {
      setError(getErrorMessage(e, 'Không lưu được, vui lòng thử lại.'))
    } finally {
      savingRef.current = false
      setSaving(false)
      if (!editor.isDestroyed && !pendingRef.current) {
        editor.setEditable(true, false)
        if (hadFocus) editor.commands.focus()
      }
    }
  }, [editor, readOnly, draftKey, flushDraft, loadServerDoc, markDirty, showConflicts, onSave])

  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      if (!(event.ctrlKey || event.metaKey) || event.altKey || event.shiftKey || event.key.toLowerCase() !== 's') return
      event.preventDefault()
      void save()
    }
    window.addEventListener('keydown', onKeyDown)
    return () => window.removeEventListener('keydown', onKeyDown)
  }, [save])

  // Đóng hoặc tải lại tab khi chưa lưu: trình duyệt hỏi lại
  useEffect(() => {
    if (!dirty) return
    const onBeforeUnload = (event: BeforeUnloadEvent) => {
      flushDraft()
      event.preventDefault()
    }
    window.addEventListener('beforeunload', onBeforeUnload)
    return () => window.removeEventListener('beforeunload', onBeforeUnload)
  }, [dirty, flushDraft])

  const discardDraft = () => {
    if (draftTimer.current) window.clearTimeout(draftTimer.current)
    draftTimer.current = null
    clearAppraisalDraft(draftKey)
    loadServerDoc(serverDoc, serverVersion)
    markDirty(false)
    setRestoredAt(null)
    setError(null)
  }

  const confirmChoices = (choices: Record<string, AppraisalConflictChoice>) => {
    if (!pending) return
    choicesRef.current = { ...choicesRef.current, ...choices }
    void save({ version: pending.version, choices: choicesRef.current })
  }

  const cancelConflicts = () => {
    showConflicts(null)
    setError(null)
    editor?.setEditable(true, false)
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
    `rounded-md p-1.5 transition-colors cursor-pointer ${
      active
        ? 'bg-[#123A4D] text-white'
        : 'text-slate-500 hover:bg-slate-100 hover:text-slate-900'
    }`

  return (
    <div className={`space-y-4 ${saving ? 'pointer-events-none' : ''}`} aria-busy={saving}>
      {restoredAt && !readOnly && (
        <div className="flex flex-wrap items-center justify-between gap-x-3 gap-y-1 rounded-xl border border-amber-200/80 bg-amber-50/75 px-4 py-2 text-xs text-amber-900 appraisal-noprint">
          <span>
            Đã khôi phục bản nháp chưa lưu từ <strong className="font-semibold">{formatDateTime(restoredAt)}</strong>. Bấm “Lưu” để ghi vào hồ sơ.
          </span>
          <button
            type="button"
            onClick={discardDraft}
            className="font-semibold text-amber-950 underline underline-offset-2 hover:text-amber-700 cursor-pointer"
          >
            Bỏ bản nháp
          </button>
        </div>
      )}
      {pending && (
        <ConflictDialog
          key={`${pending.version}:${pending.items.map((i) => i.block_id).join()}`}
          conflicts={pending.items}
          currentUserId={userId}
          saving={saving}
          error={error}
          onConfirm={confirmChoices}
          onCancel={cancelConflicts}
        />
      )}
      {!readOnly && (
        <div className="sticky top-0 z-10 flex flex-wrap items-center gap-0.5 rounded-xl border border-slate-200/90 bg-white/95 backdrop-blur px-2.5 py-1.5 shadow-[0_1px_3px_rgba(15,23,42,0.05)] appraisal-noprint">
          <button type="button" title="Đậm" className={btn(editor.isActive('bold'))} onClick={() => editor.chain().focus().toggleBold().run()}><Bold className="w-4 h-4" /></button>
          <button type="button" title="Nghiêng" className={btn(editor.isActive('italic'))} onClick={() => editor.chain().focus().toggleItalic().run()}><Italic className="w-4 h-4" /></button>
          <button type="button" title="Gạch chân" className={btn(editor.isActive('underline'))} onClick={() => editor.chain().focus().toggleUnderline().run()}><Underline className="w-4 h-4" /></button>
          <span className="mx-1.5 h-4 w-px bg-slate-200" />
          <button type="button" title="Tiêu đề 2" className={btn(editor.isActive('heading', { level: 2 }))} onClick={() => editor.chain().focus().toggleHeading({ level: 2 }).run()}><Heading2 className="w-4 h-4" /></button>
          <button type="button" title="Tiêu đề 3" className={btn(editor.isActive('heading', { level: 3 }))} onClick={() => editor.chain().focus().toggleHeading({ level: 3 }).run()}><Heading3 className="w-4 h-4" /></button>
          <button type="button" title="Danh sách" className={btn(editor.isActive('bulletList'))} onClick={() => editor.chain().focus().toggleBulletList().run()}><List className="w-4 h-4" /></button>
          <button type="button" title="Danh sách số" className={btn(editor.isActive('orderedList'))} onClick={() => editor.chain().focus().toggleOrderedList().run()}><ListOrdered className="w-4 h-4" /></button>
          <button type="button" title="Trích dẫn" className={btn(editor.isActive('blockquote'))} onClick={() => editor.chain().focus().toggleBlockquote().run()}><Quote className="w-4 h-4" /></button>
          <button type="button" title="Đường kẻ" className={btn(false)} onClick={() => editor.chain().focus().setHorizontalRule().run()}><Minus className="w-4 h-4" /></button>
          <div className="ml-auto flex items-center gap-2.5 pl-2">
            <span
              role="status"
              className={`text-xs ${
                error ? 'text-red-600 font-medium' : dirty ? 'text-amber-700 font-medium' : 'text-slate-400'
              }`}
            >
              {saving ? 'Đang lưu...' : (error ?? (dirty ? 'Chưa lưu' : 'Đã lưu'))}
            </span>
            <button
              type="button"
              title="Lưu (Ctrl+S)"
              disabled={!dirty || saving}
              onClick={() => void save()}
              className="inline-flex items-center gap-1.5 rounded-lg bg-[#123A4D] px-3 py-1.5 text-xs font-medium text-white shadow-2xs hover:bg-[#0D2B3A] disabled:opacity-45 disabled:cursor-not-allowed transition-colors cursor-pointer"
            >
              {saving ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Save className="w-3.5 h-3.5" />} Lưu
            </button>
          </div>
        </div>
      )}
      <div ref={containerRef} className={`relative ${readOnly ? '' : 'pl-11'}`}>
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
