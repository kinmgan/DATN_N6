import type {
  AppraisalDocNode,
  AppraisalFlowBrief,
  AppraisalStage,
  AppraisalStageStatus,
  AppraisalSectionLabel,
  AppraisalSectionStatus,
  AppraisalSectionView,
} from '@shared/index'

export const SECTION_LABEL_META: Record<
  AppraisalSectionLabel,
  { text: string; hint: string; className: string }
> = {
  INSUFFICIENT_EVIDENCE: {
    text: 'Không đủ căn cứ',
    hint: 'AI không tìm đủ tài liệu để kết luận mục này.',
    className: 'bg-amber-50 text-amber-800 border-amber-200',
  },
  CIC_ID_MISMATCH: {
    text: 'Định danh CIC không khớp',
    hint: 'Mã số thuế hoặc tên doanh nghiệp trên báo cáo CIC không khớp với thông tin hồ sơ.',
    className: 'bg-red-50 text-red-700 border-red-200',
  },
  EXTERNAL_UNAVAILABLE: {
    text: 'Nguồn ngoài gián đoạn',
    hint: 'Lời gọi CIC/T24 lỗi hoặc hết thời gian chờ khi sinh mục này.',
    className: 'bg-amber-50 text-amber-800 border-amber-200',
  },
  STALE: {
    text: 'Đã cũ',
    hint: 'Tài liệu hồ sơ đã thay đổi từ lần sinh gần nhất. Bấm "Sinh lại" để cập nhật.',
    className: 'bg-sky-50 text-sky-800 border-sky-200',
  },
  TEMPLATE_CHANGED: {
    text: 'Template đã đổi',
    hint: 'Định nghĩa field đã đổi sau lần sinh. Sinh lại để áp dụng.',
    className: 'bg-violet-50 text-violet-800 border-violet-200',
  },
  REMOVED_FROM_TEMPLATE: {
    text: 'Đã bỏ khỏi template',
    hint: 'Mục này đã bị quản trị viên xóa khỏi template. Có thể gỡ khỏi trang.',
    className: 'bg-slate-100 text-slate-700 border-slate-300',
  },
  CROSS_CHECK_ALERT: {
    text: 'Có sai lệch đối chiếu',
    hint: 'Hệ thống tự động phát hiện chênh lệch số liệu giữa các nguồn. Bấm vào từng ô để xem chi tiết hai vế.',
    className: 'bg-red-50 text-red-700 border-red-200',
  },
}

export const CELL_FLAG_TEXT: Record<string, string> = {
  SOURCE_MISMATCH: 'Số liệu không khớp nguồn',
  CITATION_DROPPED: 'Chưa có trích dẫn nguồn',
  FORMAT_ERROR: 'Lỗi định dạng giá trị',
  CROSS_CHECK_WARNING: 'Đối chiếu chéo: chênh lệch cần lưu ý',
  CROSS_CHECK_MISMATCH: 'Đối chiếu chéo: sai lệch trọng yếu giữa các nguồn',
}

export const STATUS_TEXT: Record<AppraisalSectionStatus, string> = {
  NOT_GENERATED: 'Chưa sinh',
  GENERATING: 'Đang sinh',
  FAILED: 'Lỗi, thử lại',
  DONE: 'Đã sinh',
}

/** `2025` -> `Năm 2025`; `2025-6T` -> `6 tháng 2025`; `2025-Q2` -> `Quý 2/2025` */
export function formatPeriod(period: string): string {
  const m = /^(\d{4})(?:-(6T|Q([1-4])))?$/.exec(period)
  if (!m) return period
  if (!m[2]) return `Năm ${m[1]}`
  if (m[2] === '6T') return `6 tháng ${m[1]}`
  return `Quý ${m[3]}/${m[1]}`
}

export function formatDateTime(iso: string): string {
  return new Date(iso).toLocaleString('vi-VN', { hour12: false })
}

/** Gom chữ của một node TipTap (dùng cho xem trước xung đột và lịch sử) */
export function nodeText(node: AppraisalDocNode | null | undefined): string {
  if (!node) return ''
  if (node.type === 'text') return node.text ?? ''
  const inner = (node.content ?? []).map(nodeText)
  return node.type === 'paragraph' || node.type === 'heading' ? inner.join('') : inner.join('\n')
}

export function hasProblem(section: AppraisalSectionView): boolean {
  return section.labels.length > 0 || section.status === 'FAILED'
}

/** Màu của giai đoạn / kết luận: xám chưa xử lý xong, xanh đạt, vàng cần bổ sung, đỏ không đạt */
export const STAGE_STYLE: Record<
  AppraisalStageStatus,
  { label: string; dot: string; panel: string; badge: string }
> = {
  PENDING: {
    label: 'Chưa xử lý xong',
    dot: 'bg-slate-300 border-slate-300',
    panel: 'border-slate-200/90 bg-white text-slate-600',
    badge: 'border-slate-200 bg-slate-100 text-slate-600',
  },
  PASS: {
    label: 'Đạt',
    dot: 'bg-emerald-500 border-emerald-500',
    panel: 'border-emerald-200 bg-emerald-50/90 text-emerald-800',
    badge: 'border-emerald-200 bg-emerald-50 text-emerald-700',
  },
  NEEDS_SUPPLEMENT: {
    label: 'Cần bổ sung',
    dot: 'bg-amber-400 border-amber-400',
    panel: 'border-amber-200 bg-amber-50/90 text-amber-800',
    badge: 'border-amber-200 bg-amber-50 text-amber-800',
  },
  FAIL: {
    label: 'Không đạt',
    dot: 'bg-red-500 border-red-500',
    panel: 'border-red-200 bg-red-50/90 text-red-700',
    badge: 'border-red-200 bg-red-50 text-red-700',
  },
}

/** Giai đoạn đầu tiên đang chặn đứng trước `stage` (lý do khóa) */
export function blockingStage(stages: AppraisalStage[], stage: AppraisalStage): AppraisalStage | undefined {
  return stages.find((s) => s.stage < stage.stage && (s.stage === 3 ? s.status === 'PENDING' : s.status !== 'PASS'))
}

export function stageStatusLabel(stage: AppraisalStage): string {
  if (stage.stage === 3 && stage.status === 'NEEDS_SUPPLEMENT') return 'Cần làm rõ'
  return STAGE_STYLE[stage.status].label
}

const DECISION_SHORT_LABEL: Record<string, string> = {
  APPROVE: 'Đề xuất cho vay',
  CONDITIONAL: 'Cho vay có điều kiện',
  REJECT: 'Từ chối',
}

export function conclusionDecisionLabel(decision: string | null | undefined): string | null {
  if (!decision) return null
  return DECISION_SHORT_LABEL[decision] ?? null
}

export function stageCaption(
  stages: AppraisalStage[],
  stage: AppraisalStage,
  brief?: AppraisalFlowBrief | null,
): string {
  if (stage.locked) {
    const blocker = blockingStage(stages, stage)
    if (!blocker) return 'Đang khóa'
    return blocker.stage === 3 ? `Mở khi "${blocker.label}" xong` : `Mở khi "${blocker.label}" đạt`
  }
  const progress = `${stage.done}/${stage.total} mục`
  switch (stage.status) {
    case 'PENDING':
      if (stage.generating > 0) return `Đang sinh · ${progress}`
      if (stage.failed > 0) return `${stage.failed} mục lỗi · ${progress}`
      return `Chờ sinh · ${progress}`
    case 'PASS':
      if (stage.total === 0) return 'Không có mục nào'
      if (stage.stage === 4) {
        if (brief?.has_conclusion) {
          return conclusionDecisionLabel(brief.conclusion_decision) ?? 'Đã kết luận'
        }
        return 'Chờ kết luận'
      }
      if (stage.items.length > 0) {
        const unit = stage.stage === 3 ? 'hạng mục' : 'tiêu chí'
        return `Đạt · ${stage.items.length}/${stage.items.length} ${unit}`
      }
      return `Xong · ${progress}`
    default: {
      const label = stageStatusLabel(stage)
      if (stage.items.length === 0) return label
      const passed = stage.items.filter((i) => i.overridden || i.result === 'PASS').length
      return `${label} · ${passed}/${stage.items.length} đạt`
    }
  }
}
