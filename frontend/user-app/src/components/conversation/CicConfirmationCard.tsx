import { useState } from 'react'
import { ShieldAlert } from 'lucide-react'
import { getErrorMessage } from '@/lib/api-client'
import { externalQueryService } from '@/services/external-query.service'
import { useConversationStore } from '@/stores/conversation.store'

/** AI-09: agent không tự tra CIC; chuyên viên xác nhận, bản ghi kiểm toán mang tên người xác nhận. */
export function CicConfirmationCard({ turnId }: { turnId: string }) {
  const pending = useConversationStore((s) => s.cicConfirmations[turnId])
  const isSendingTurn = useConversationStore((s) => s.isSendingTurn)
  const sendMessage = useConversationStore((s) => s.sendMessage)
  const [consented, setConsented] = useState(false)
  const [status, setStatus] = useState<'idle' | 'loading' | 'done'>('idle')
  const [error, setError] = useState<string | null>(null)

  if (!pending) return null

  const runQuery = async () => {
    setStatus('loading')
    setError(null)
    try {
      await externalQueryService.queryCic(pending.workspaceId, {
        tax_code: null,
        force_refresh: false,
      })
      setStatus('done')
    } catch (err: unknown) {
      setError(getErrorMessage(err, 'Tra cứu CIC thất bại'))
      setStatus('idle')
    }
  }

  return (
    <div className="space-y-2 rounded-xl border border-amber-200 bg-amber-50/80 px-3.5 py-3 text-xs text-amber-900">
      <div className="flex items-center gap-2 font-semibold">
        <ShieldAlert className="w-3.5 h-3.5 shrink-0" />
        <span>Chưa có dữ liệu CIC cho hồ sơ này</span>
      </div>

      {status === 'done' ? (
        <>
          <p>Đã tra cứu CIC. Hỏi lại để trợ lý phân tích trên dữ liệu vừa lấy.</p>
          <button
            type="button"
            disabled={isSendingTurn}
            onClick={() => void sendMessage(pending.workspaceId, pending.threadId, pending.query).catch(() => undefined)}
            className="rounded-lg bg-accent px-3 py-1.5 font-semibold text-white disabled:opacity-50"
          >
            Hỏi lại câu này
          </button>
        </>
      ) : (
        <>
          <label className="flex items-start gap-2">
            <input
              type="checkbox"
              checked={consented}
              onChange={(e) => setConsented(e.target.checked)}
              className="mt-0.5"
            />
            <span>Tôi xác nhận tra cứu phục vụ thẩm định hồ sơ này và khách hàng đã đồng ý.</span>
          </label>
          <button
            type="button"
            disabled={!consented || status === 'loading'}
            onClick={() => void runQuery()}
            className="rounded-lg bg-accent px-3 py-1.5 font-semibold text-white disabled:opacity-50"
          >
            {status === 'loading' ? 'Đang tra cứu...' : 'Xác nhận tra cứu CIC'}
          </button>
        </>
      )}

      {error && (
        <p role="alert" className="text-red-700">
          {error}
        </p>
      )}
    </div>
  )
}
