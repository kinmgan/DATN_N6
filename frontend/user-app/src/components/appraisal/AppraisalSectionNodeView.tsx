import { NodeViewWrapper, type NodeViewProps } from '@tiptap/react'
import { AppraisalSectionBlock } from './AppraisalSectionBlock'
import { useAppraisalContext } from './appraisalContext'

/** Cầu nối TipTap: lấy dữ liệu section từ context rồi vẽ khối AI */
export function AppraisalSectionNodeView({ node, updateAttributes, deleteNode }: NodeViewProps) {
  const ctx = useAppraisalContext()
  const sectionId = node.attrs.sectionId as string
  const section = ctx.sections[sectionId]
  const hidden = Boolean(node.attrs.hidden)

  return (
    <NodeViewWrapper
      data-block-id={node.attrs.blockId}
      data-hidden={hidden ? 'true' : undefined}
      className="appraisal-section-wrapper my-4"
    >
      {section ? (
        <AppraisalSectionBlock
          section={section}
          hidden={hidden}
          busy={ctx.isBusy(sectionId)}
          readOnly={ctx.readOnly}
          onToggleHidden={() => updateAttributes({ hidden: !hidden })}
          onRemoveFromPage={deleteNode}
        />
      ) : (
        <div className="rounded-xl border border-line bg-surface px-4 py-3 text-sm text-muted">
          Không tải được dữ liệu của mục này.
        </div>
      )}
    </NodeViewWrapper>
  )
}
