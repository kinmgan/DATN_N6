import { NodeViewWrapper, type NodeViewProps } from '@tiptap/react'
import { CheckCircle2, FileCheck2, ShieldAlert, Trash2, XCircle } from 'lucide-react'
import { useAppraisalContext } from './appraisalContext'

export type ConclusionDecision = 'APPROVE' | 'CONDITIONAL' | 'REJECT'

export const CONCLUSION_DECISION_META: Record<
  ConclusionDecision,
  {
    label: string
    shortLabel: string
    badge: string
    border: string
    activeBtn: string
  }
> = {
  APPROVE: {
    label: 'Đề xuất cho vay',
    shortLabel: 'Cho vay',
    badge: 'border-emerald-200 bg-emerald-50 text-emerald-700',
    border: 'border-l-[3px] border-l-emerald-600',
    activeBtn: 'border-emerald-600 bg-emerald-50 text-emerald-800 ring-1 ring-emerald-600/20',
  },
  CONDITIONAL: {
    label: 'Cho vay có điều kiện',
    shortLabel: 'Cho vay có điều kiện',
    badge: 'border-amber-200 bg-amber-50 text-amber-800',
    border: 'border-l-[3px] border-l-amber-500',
    activeBtn: 'border-amber-500 bg-amber-50 text-amber-900 ring-1 ring-amber-500/20',
  },
  REJECT: {
    label: 'Từ chối',
    shortLabel: 'Từ chối',
    badge: 'border-red-200 bg-red-50 text-red-700',
    border: 'border-l-[3px] border-l-red-600',
    activeBtn: 'border-red-600 bg-red-50 text-red-800 ring-1 ring-red-600/20',
  },
}

const DECISIONS: Array<{
  value: ConclusionDecision
  icon: typeof CheckCircle2
}> = [
  { value: 'APPROVE', icon: CheckCircle2 },
  { value: 'CONDITIONAL', icon: ShieldAlert },
  { value: 'REJECT', icon: XCircle },
]

/** Khối kết luận có cấu trúc của chuyên viên (lưu trong doc JSON, không cần bảng DB mới). */
export function AnalystConclusionNodeView({ node, updateAttributes, deleteNode }: NodeViewProps) {
  const ctx = useAppraisalContext()
  const readOnly = ctx.readOnly
  const decision = (node.attrs.decision || '') as ConclusionDecision | ''
  const amount = String(node.attrs.amount ?? '')
  const term = String(node.attrs.term ?? '')
  const conditions = String(node.attrs.conditions ?? '')
  const rationale = String(node.attrs.rationale ?? '')
  const meta = decision ? CONCLUSION_DECISION_META[decision] : null

  return (
    <NodeViewWrapper
      data-block-id={node.attrs.blockId}
      data-analyst-conclusion="true"
      className="my-4"
    >
      <section
        contentEditable={false}
        className={`rounded-xl border border-[#123A4D]/20 bg-white overflow-hidden shadow-[0_2px_6px_rgba(18,58,77,0.06)] ${
          meta ? meta.border : 'border-l-[3px] border-l-[#123A4D]'
        }`}
      >
        {/* Tiêu đề phiếu kết luận */}
        <div className="flex flex-wrap items-center gap-2 px-4 py-3 bg-[#F0F6F9]/80 border-b border-slate-200/80">
          <FileCheck2 className="w-4 h-4 text-[#123A4D] shrink-0" />
          <h3 className="text-[15px] font-semibold tracking-tight text-slate-900">
            Kết luận của chuyên viên
          </h3>
          {meta && (
            <span
              className={`text-[11px] font-semibold rounded-full border px-2.5 py-0.5 whitespace-nowrap ${meta.badge}`}
            >
              {meta.label}
            </span>
          )}
          {!readOnly && (
            <button
              type="button"
              onClick={deleteNode}
              title="Hủy khối kết luận để quay về trạng thái chờ kết luận"
              className="ml-auto inline-flex items-center gap-1 rounded-lg px-2 py-1 text-xs font-medium text-slate-500 hover:bg-red-50 hover:text-red-600 transition-colors cursor-pointer appraisal-noprint"
            >
              <Trash2 className="w-3.5 h-3.5" />
              <span>Hủy kết luận</span>
            </button>
          )}
        </div>

        {/* Nội dung có cấu trúc */}
        <div className="p-4 space-y-3.5">
          {/* 1. Chọn quyết định */}
          <div>
            <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-500 mb-2">
              Đề xuất quyết định
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-2">
              {DECISIONS.map(({ value, icon: Icon }) => {
                const itemMeta = CONCLUSION_DECISION_META[value]
                const active = decision === value
                return (
                  <button
                    key={value}
                    type="button"
                    disabled={readOnly}
                    onClick={() => updateAttributes({ decision: value })}
                    className={`flex items-center justify-center gap-1.5 rounded-lg border px-3 py-2 text-xs font-semibold transition-all cursor-pointer disabled:cursor-default ${
                      active
                        ? itemMeta.activeBtn
                        : 'border-slate-200 bg-white text-slate-600 hover:bg-slate-50 hover:text-slate-900 disabled:opacity-60'
                    }`}
                  >
                    <Icon className="w-3.5 h-3.5 shrink-0" />
                    <span>{itemMeta.label}</span>
                  </button>
                )
              })}
            </div>
          </div>

          {/* 2. Số tiền & thời hạn */}
          {decision !== 'REJECT' && (
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <label className="block">
                <span className="block text-xs font-medium text-slate-600 mb-1">Số tiền đề xuất</span>
                <input
                  type="text"
                  value={amount}
                  disabled={readOnly}
                  onChange={(e) => updateAttributes({ amount: e.target.value })}
                  placeholder="VD: 50 tỷ VND"
                  className="w-full rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-sm text-slate-900 placeholder:text-slate-400 focus:border-[#123A4D] focus:outline-none disabled:bg-slate-50 disabled:text-slate-700"
                />
              </label>
              <label className="block">
                <span className="block text-xs font-medium text-slate-600 mb-1">Thời hạn vay</span>
                <input
                  type="text"
                  value={term}
                  disabled={readOnly}
                  onChange={(e) => updateAttributes({ term: e.target.value })}
                  placeholder="VD: 12 tháng"
                  className="w-full rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-sm text-slate-900 placeholder:text-slate-400 focus:border-[#123A4D] focus:outline-none disabled:bg-slate-50 disabled:text-slate-700"
                />
              </label>
            </div>
          )}

          {/* 3. Điều kiện đi kèm (nổi bật khi Cho vay có điều kiện) */}
          {decision !== 'REJECT' && (
            <label className="block">
              <span className="block text-xs font-medium text-slate-600 mb-1">
                Điều kiện đi kèm{decision === 'CONDITIONAL' ? ' *' : ' (nếu có)'}
              </span>
              <textarea
                rows={2}
                value={conditions}
                disabled={readOnly}
                onChange={(e) => updateAttributes({ conditions: e.target.value })}
                placeholder="VD: Bổ sung chứng thư định giá TSBĐ trước giải ngân; cam kết luân chuyển dòng tiền qua tài khoản..."
                className="w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm text-slate-900 placeholder:text-slate-400 focus:border-[#123A4D] focus:outline-none disabled:bg-slate-50 disabled:text-slate-700 resize-y"
              />
            </label>
          )}

          {/* 4. Lý do chính */}
          <label className="block">
            <span className="block text-xs font-medium text-slate-600 mb-1">Lý do chính</span>
            <textarea
              rows={3}
              value={rationale}
              disabled={readOnly}
              onChange={(e) => updateAttributes({ rationale: e.target.value })}
              placeholder="Tóm tắt các căn cứ trọng yếu dẫn tới đề xuất trên..."
              className="w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm text-slate-900 placeholder:text-slate-400 focus:border-[#123A4D] focus:outline-none disabled:bg-slate-50 disabled:text-slate-700 resize-y"
            />
          </label>
        </div>
      </section>
    </NodeViewWrapper>
  )
}
