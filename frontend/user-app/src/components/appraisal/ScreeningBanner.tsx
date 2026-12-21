import type { AppraisalScreening, AppraisalScreeningItem, AppraisalScreeningResult } from '@shared/index'
import { AlertTriangle, CheckCircle2, HelpCircle, Loader2, XCircle } from 'lucide-react'
import { useState } from 'react'
import { SCREENING_STYLE } from './appraisalUtils'

const HEADLINE: Record<AppraisalScreeningResult, string> = {
  PASS: 'Sàng lọc: đạt. Các trang sau được sinh tiếp.',
  NEEDS_SUPPLEMENT: 'Sàng lọc: cần bổ sung. Hồ sơ vẫn đi tiếp, ghi nhận để yêu cầu bổ sung.',
  FAIL: 'Sàng lọc: không đạt điều kiện tiên quyết.',
  UNKNOWN: 'Sàng lọc: chưa đủ căn cứ để kết luận. Hồ sơ vẫn đi tiếp, cần kiểm tra lại.',
}

function ItemIcon({ item }: { item: AppraisalScreeningItem }) {
  if (item.status === 'GENERATING' || item.status === 'NOT_GENERATED') return <Loader2 className="w-3.5 h-3.5 animate-spin" />
  if (item.result === 'PASS') return <CheckCircle2 className="w-3.5 h-3.5" />
  if (item.result === 'FAIL') return <XCircle className="w-3.5 h-3.5" />
  if (item.result === 'NEEDS_SUPPLEMENT') return <AlertTriangle className="w-3.5 h-3.5" />
  return <HelpCircle className="w-3.5 h-3.5" />
}

function itemText(item: AppraisalScreeningItem): string {
  if (item.status === 'NOT_GENERATED') return 'chờ sinh'
  if (item.status === 'GENERATING') return 'đang sinh'
  if (item.status === 'FAILED') return 'lỗi khi sinh'
  return SCREENING_STYLE[item.result].label.toLowerCase()
}

interface ScreeningBannerProps {
  screening: AppraisalScreening
  readOnly: boolean
  onOpenSection: (item: AppraisalScreeningItem) => void
  onContinue: () => Promise<void>
}

/** Kết quả cổng sàng lọc (bước 2). Khi "Không đạt", các trang sau chỉ được sinh khi chuyên viên bấm "Vẫn tiếp tục". */
export function ScreeningBanner({ screening, readOnly, onOpenSection, onContinue }: ScreeningBannerProps) {
  const [confirming, setConfirming] = useState(false)
  const [sending, setSending] = useState(false)
  if (screening.items.length === 0) return null

  const style = screening.finished ? SCREENING_STYLE[screening.result] : SCREENING_STYLE.UNKNOWN
  const headline = screening.finished ? HEADLINE[screening.result] : 'Đang sàng lọc (bước 2). Các trang sau sẽ được sinh khi sàng lọc xong.'

  const submit = async () => {
    setSending(true)
    try {
      await onContinue()
      setConfirming(false)
    } finally {
      setSending(false)
    }
  }

  return (
    <section role="status" className={`rounded-xl border px-3.5 py-2.5 text-xs appraisal-noprint ${style.className}`}>
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="min-w-0 space-y-1.5">
          <p className="font-semibold">{headline}</p>
          <ul className="flex flex-wrap gap-x-4 gap-y-1">
            {screening.items.map((item) => (
              <li key={item.section_id}>
                <button type="button" onClick={() => onOpenSection(item)} className="inline-flex items-center gap-1 underline-offset-2 hover:underline cursor-pointer">
                  <ItemIcon item={item} />
                  {item.title}: {itemText(item)}
                </button>
              </li>
            ))}
          </ul>
          {screening.blocked && <p>Các trang sau chưa được sinh. Xem lý do trong từng mục, rồi quyết định có thẩm định tiếp hay không.</p>}
        </div>
        {screening.can_continue && !readOnly && !confirming && (
          <button type="button" onClick={() => setConfirming(true)} className="shrink-0 rounded-lg border border-current/30 bg-surface-elevated px-3 py-1.5 font-medium text-heading hover:bg-surface cursor-pointer">
            {screening.blocked ? 'Vẫn tiếp tục' : 'Sinh các trang còn lại'}
          </button>
        )}
      </div>
      {confirming && (
        <div className="mt-2 flex flex-wrap items-center gap-2 border-t border-current/20 pt-2">
          <span>{screening.blocked ? 'Hồ sơ không đạt sàng lọc. Vẫn sinh các trang còn lại?' : 'Sinh các trang còn lại của hồ sơ?'}</span>
          <button type="button" onClick={() => void submit()} disabled={sending} className="rounded-lg bg-brand px-3 py-1 font-medium text-white disabled:opacity-50 cursor-pointer">
            {sending ? 'Đang gửi...' : 'Xác nhận'}
          </button>
          <button type="button" onClick={() => setConfirming(false)} disabled={sending} className="rounded-lg border border-current/30 px-3 py-1 cursor-pointer">
            Hủy
          </button>
        </div>
      )}
    </section>
  )
}
