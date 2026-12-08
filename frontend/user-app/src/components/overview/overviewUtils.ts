import type { OverviewOut, OverviewSectionOut } from '@shared/index'

/** Trạng thái hiển thị (thân thiện) của một khối tổng quan */
export type SectionViewState = 'generating' | 'failed' | 'empty' | 'ready'

/** Khối được yêu cầu cập nhật nhưng chưa thấy kết quả mới: lưu turn_id cũ để nhận biết */
export type PendingMap = Record<string, { prevTurnId: string | null }>

export const POLL_INTERVAL_MS = 3000
/** Sau thời gian này mà vẫn chưa thấy kết quả mới thì thôi chờ, hiện nội dung đang có */
export const PENDING_TIMEOUT_MS = 90_000

export function isAwaitingNewResult(
  section: OverviewSectionOut,
  pending: PendingMap,
): boolean {
  const entry = pending[section.section_id]
  if (!entry) return false
  return (section.result?.turn_id ?? null) === entry.prevTurnId
}

export function getSectionViewState(
  section: OverviewSectionOut,
  opts: { awaiting: boolean; needsGeneration: boolean },
): SectionViewState {
  const { result } = section
  if (opts.awaiting) return 'generating'
  if (!result) return opts.needsGeneration ? 'generating' : 'empty'
  if (result.status === 'RECEIVED' || result.status === 'PROCESSING') {
    return result.is_stuck ? 'failed' : 'generating'
  }
  if (result.status === 'FAILED' || result.status === 'CANCELED') return 'failed'
  if (!result.answer || !result.answer.trim()) return 'empty'
  return 'ready'
}

/** Có cần tiếp tục hỏi lại máy chủ để cập nhật tiến độ hay không */
export function shouldPoll(data: OverviewOut | undefined, pending: PendingMap): boolean {
  if (!data) return false
  if (data.is_generating) return true
  return data.sections.some((s) => isAwaitingNewResult(s, pending))
}

export function formatUpdatedAt(isoDate: string): string {
  const date = new Date(isoDate)
  if (Number.isNaN(date.getTime())) return ''
  const p = (n: number) => String(n).padStart(2, '0')
  return `${p(date.getHours())}:${p(date.getMinutes())} ${p(date.getDate())}/${p(date.getMonth() + 1)}/${date.getFullYear()}`
}

export function sortSections(sections: OverviewSectionOut[]): OverviewSectionOut[] {
  return [...sections].sort((a, b) => a.position - b.position)
}

export function sectionAnchorId(sectionId: string): string {
  return `overview-section-${sectionId}`
}

const FINAL_ANSWER_FIELD_RE = /"final_answer"\s*:\s*"((?:[^"\\]|\\.)*)"/

/**
 * Đôi khi mô hình trả về cả khối JSON (có trường final_answer) thay vì văn bản.
 * Lấy lại phần câu trả lời để trang Tổng quan luôn hiển thị văn bản sạch.
 */
function unwrapJsonAnswer(raw: string): string {
  const text = raw.trim()
  if (!text.startsWith('```') && !text.startsWith('{')) return raw
  const unfenced = text
    .replace(/^```(?:json)?\s*/i, '')
    .replace(/```\s*$/, '')
    .trim()
  try {
    const parsed: unknown = JSON.parse(unfenced)
    if (parsed && typeof parsed === 'object' && 'final_answer' in parsed) {
      const answer = (parsed as { final_answer?: unknown }).final_answer
      if (typeof answer === 'string') return answer
    }
  } catch {
    // JSON bị cắt dở: thử lấy riêng trường final_answer
  }
  const match = FINAL_ANSWER_FIELD_RE.exec(unfenced)
  if (match) {
    try {
      return JSON.parse(`"${match[1]}"`) as string
    } catch {
      return match[1].replace(/\\n/g, '\n').replace(/\\"/g, '"')
    }
  }
  return raw
}

/**
 * Làm sạch câu trả lời để đọc: bỏ khối JSON bọc ngoài, dòng chú thích nguồn (dạng "[1] Tham khảo từ ...")
 * và các mã trích dẫn như [1], (Tên tài liệu, trang 3). Trang Tổng quan chỉ để đọc và hỏi nhanh.
 */
export function cleanOverviewAnswer(raw: string): string {
  return unwrapJsonAnswer(raw)
    .replace(/^[ \t]*\[\d+\][ \t]+\S.*$/gm, '')
    .replace(/[ \t]*\(\s*[^()\n]{2,140}?,\s*(?:trang|tr\.?|page|p\.?)\s*\d+\s*\)/gi, '')
    .replace(/[ \t]*\[\s*\d+(?:\s*[,;-]\s*\d+)*\s*\]/g, '')
    .replace(/[ \t]*\[\s*(?:CIC|T24)\s*\]/gi, '')
    .replace(/[ \t]+([.,;:])/g, '$1')
    .replace(/\n{3,}/g, '\n\n')
    .trim()
}
