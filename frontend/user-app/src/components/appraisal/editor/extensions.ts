import { Extension, Node, mergeAttributes } from '@tiptap/core'
import { ReactNodeViewRenderer } from '@tiptap/react'
import StarterKit from '@tiptap/starter-kit'
import { Plugin, PluginKey } from '@tiptap/pm/state'
import { Decoration, DecorationSet } from '@tiptap/pm/view'
import { AnalystConclusionNodeView } from '../AnalystConclusionNodeView'
import { AppraisalSectionNodeView } from '../AppraisalSectionNodeView'

/** Các loại khối cấp cao nhất mang `blockId`, `hidden` (mục 0.9 của kế hoạch) */
const BLOCK_TYPES = [
  'paragraph',
  'heading',
  'bulletList',
  'orderedList',
  'blockquote',
  'horizontalRule',
  'appraisalSection',
  'analystConclusion',
]

function newBlockId(): string {
  return crypto.randomUUID()
}

export const BlockMeta = Extension.create({
  name: 'blockMeta',

  addGlobalAttributes() {
    return [
      {
        types: BLOCK_TYPES,
        attributes: {
          blockId: {
            default: null,
            keepOnSplit: false,
            parseHTML: (el) => el.getAttribute('data-block-id'),
            renderHTML: (attrs) => (attrs.blockId ? { 'data-block-id': attrs.blockId } : {}),
          },
          hidden: {
            default: false,
            keepOnSplit: false,
            parseHTML: (el) => el.getAttribute('data-hidden') === 'true',
            renderHTML: (attrs) => (attrs.hidden ? { 'data-hidden': 'true' } : {}),
          },
        },
      },
    ]
  },

  /** Khối cấp cao nhất thiếu hoặc trùng `blockId` thì gán mã mới */
  addProseMirrorPlugins() {
    const editor = this.editor
    return [
      /** Gợi ý "Nhấn / để chèn các khối" trên đoạn trống đang đặt con trỏ */
      new Plugin({
        key: new PluginKey('appraisalEmptyPlaceholder'),
        props: {
          decorations: (state) => {
            const { selection } = state
            if (!editor.isEditable || !selection.empty) return null
            const $from = selection.$from
            if ($from.depth !== 1 || $from.parent.type.name !== 'paragraph' || $from.parent.content.size > 0) return null
            return DecorationSet.create(state.doc, [
              Decoration.node($from.before(), $from.after(), {
                class: 'appraisal-empty-focus',
                'data-placeholder': 'Nhấn / để chèn các khối',
              }),
            ])
          },
        },
      }),
      new Plugin({
        key: new PluginKey('appraisalUniqueBlockId'),
        appendTransaction: (transactions, _old, state) => {
          if (!transactions.some((t) => t.docChanged)) return null
          const seen = new Set<string>()
          const tr = state.tr
          let changed = false
          state.doc.forEach((node, offset) => {
            const id = node.attrs.blockId as string | null | undefined
            if (!BLOCK_TYPES.includes(node.type.name)) return
            if (!id || seen.has(id)) {
              tr.setNodeMarkup(offset, undefined, { ...node.attrs, blockId: newBlockId() })
              changed = true
            } else {
              seen.add(id)
            }
          })
          return changed ? tr : null
        },
      }),
    ]
  },
})

/** Khối AI: chỉ đọc, kéo thả được, nội dung dựng từ dữ liệu của server qua context */
export const AppraisalSectionNode = Node.create({
  name: 'appraisalSection',
  group: 'block',
  atom: true,
  // Không để cả khối kéo/chọn nguyên khối khi bấm vào: nếu không thì không thể bôi đen chữ bên trong.
  // Kéo thả đã có BlockHandle lo (tự đặt view.dragging).
  draggable: false,
  selectable: false,

  addAttributes() {
    return {
      sectionId: {
        default: null,
        parseHTML: (el) => el.getAttribute('data-section-id'),
        renderHTML: (attrs) => ({ 'data-section-id': attrs.sectionId }),
      },
    }
  },

  parseHTML() {
    return [{ tag: 'div[data-appraisal-section]' }]
  },

  renderHTML({ HTMLAttributes }) {
    return ['div', mergeAttributes(HTMLAttributes, { 'data-appraisal-section': '' })]
  },

  addNodeView() {
    const render = ReactNodeViewRenderer(AppraisalSectionNodeView, {
      // Để trình duyệt tự xử lý chuột/phím bên trong khối AI (bôi đen chữ, bấm nút);
      // ProseMirror chỉ giữ lại các sự kiện kéo thả để BlockHandle còn đổi thứ tự được
      stopEvent: ({ event }) => !/^(drag|drop)/.test(event.type),
    })
    return (props) => {
      const view = render(props)
      const base = view.ignoreMutation?.bind(view)
      // Khối atom không có contentDOM: mặc định TipTap bắt ProseMirror đọc lại vùng chọn,
      // ProseMirror sẽ ghi đè vùng bôi đen của trình duyệt -> không bôi đen được chữ trong khối AI.
      // Bỏ qua thay đổi vùng chọn bên trong khối để giữ nguyên vùng bôi đen (phục vụ "Hỏi về đoạn này").
      view.ignoreMutation = (mutation) => mutation.type === 'selection' || (base ? base(mutation) : true)
      return view
    }
  },
})

/** Khối kết luận có cấu trúc của chuyên viên (lưu trong doc JSON, kéo thả được, không cần bảng DB mới) */
export const AnalystConclusionNode = Node.create({
  name: 'analystConclusion',
  group: 'block',
  atom: true,
  draggable: false,
  selectable: false,

  addAttributes() {
    return {
      decision: { default: '' },
      amount: { default: '' },
      term: { default: '' },
      conditions: { default: '' },
      rationale: { default: '' },
    }
  },

  parseHTML() {
    return [{ tag: 'div[data-analyst-conclusion]' }]
  },

  renderHTML({ HTMLAttributes }) {
    return ['div', mergeAttributes(HTMLAttributes, { 'data-analyst-conclusion': '' })]
  },

  addNodeView() {
    return ReactNodeViewRenderer(AnalystConclusionNodeView, {
      stopEvent: ({ event }) => !/^(drag|drop)/.test(event.type),
    })
  },
})

/** Bộ extension khớp với schema backend: chỉ paragraph, heading 2-3, danh sách, trích dẫn, đường kẻ; mark bold/italic/underline/link */
export function buildAppraisalExtensions() {
  return [
    StarterKit.configure({
      heading: { levels: [2, 3] },
      code: false,
      codeBlock: false,
      strike: false,
      link: { openOnClick: false, protocols: ['http', 'https', 'mailto'] },
    }),
    BlockMeta,
    AppraisalSectionNode,
    AnalystConclusionNode,
  ]
}
