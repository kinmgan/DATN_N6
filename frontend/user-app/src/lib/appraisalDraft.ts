import type { AppraisalDoc } from '@shared/index'

/** Bản nháp chưa lưu của trang thẩm định, giữ trong trình duyệt theo từng người dùng và từng trang */
export interface AppraisalDraft {
  /** Phiên bản mà bản nháp được soạn từ đó: phải gửi đúng số này khi lưu để server gộp đúng */
  baseVersion: number
  doc: AppraisalDoc
  savedAt: string
}

export function appraisalDraftKey(userId: string, workspaceId: string, pageId: string): string {
  return `appraisal-draft:${userId}:${workspaceId}:${pageId}`
}

export function readAppraisalDraft(key: string): AppraisalDraft | null {
  try {
    const raw = localStorage.getItem(key)
    if (!raw) return null
    const draft = JSON.parse(raw) as Partial<AppraisalDraft>
    if (typeof draft.baseVersion !== 'number' || !Array.isArray(draft.doc?.content) || !draft.savedAt) return null
    return draft as AppraisalDraft
  } catch {
    return null
  }
}

/** Trả `false` khi trình duyệt không cho ghi (hết dung lượng, bị chặn) */
export function writeAppraisalDraft(key: string, draft: AppraisalDraft): boolean {
  try {
    localStorage.setItem(key, JSON.stringify(draft))
    return true
  } catch {
    return false
  }
}

export function clearAppraisalDraft(key: string): void {
  try {
    localStorage.removeItem(key)
  } catch {
    // Trình duyệt chặn localStorage: không có gì để xóa
  }
}
