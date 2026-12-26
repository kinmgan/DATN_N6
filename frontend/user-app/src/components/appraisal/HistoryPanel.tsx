import type { AppraisalHistoryEvent } from '@shared/index'
import { useQuery } from '@tanstack/react-query'
import { Loader2, X } from 'lucide-react'
import { appraisalService } from '@/services/appraisal.service'
import { formatDateTime, nodeText } from './appraisalUtils'

const ACTION_TEXT: Record<string, string> = {
  CREATE: 'Tạo khối',
  EDIT: 'Sửa nội dung',
  MOVE: 'Di chuyển',
  HIDE: 'Ẩn khối',
  UNHIDE: 'Hiện khối',
  RESOLVE_CONFLICT: 'Giải quyết xung đột',
  REMOVE_FROM_PAGE: 'Gỡ khỏi trang',
  GENERATE: 'Sinh mục',
  REGENERATE: 'Sinh lại mục',
  GENERATION_FAILED: 'Sinh mục lỗi',
  DISABLE: 'Vô hiệu hóa field',
  ENABLE: 'Bật lại field',
}

interface HistoryPanelProps {
  workspaceId: string
  pageId: string
  onClose: () => void
}

export function HistoryPanel({ workspaceId, pageId, onClose }: HistoryPanelProps) {
  const query = useQuery({
    queryKey: ['appraisal-history', workspaceId, pageId],
    queryFn: () => appraisalService.listHistory(workspaceId, { page_id: pageId, limit: 100 }),
  })
  const events: AppraisalHistoryEvent[] = query.data ?? []

  return (
    <aside className="w-80 shrink-0 border-l border-slate-200/90 bg-white overflow-y-auto appraisal-noprint">
      <div className="flex items-center justify-between px-4 h-[64px] border-b border-slate-200/80 sticky top-0 bg-white">
        <h2 className="text-sm font-semibold text-slate-900">Lịch sử chỉnh sửa</h2>
        <button type="button" onClick={onClose} aria-label="Đóng" className="p-1 rounded-md text-slate-400 hover:bg-slate-100 hover:text-slate-800 transition-colors cursor-pointer">
          <X className="w-4 h-4" />
        </button>
      </div>
      {query.isLoading && <Loader2 className="w-4 h-4 animate-spin mx-auto mt-6 text-[#123A4D]" />}
      {query.isError && <p className="p-4 text-xs text-red-600">Không tải được lịch sử.</p>}
      {query.data && events.length === 0 && <p className="p-4 text-xs text-slate-400">Chưa có chỉnh sửa nào.</p>}
      <ul className="divide-y divide-slate-100">
        {events.map((e) => {
          const isFieldOverride = e.action === 'EDIT' && Boolean(e.field_id)
          const overrideValue =
            isFieldOverride && e.content && 'value_text' in e.content
              ? (e.content as { value_text?: string | null }).value_text
              : undefined
          return (
            <li key={e.event_id} className="px-4 py-3 space-y-1 text-xs">
              <p className="font-medium text-slate-800">
                {isFieldOverride
                  ? overrideValue
                    ? `Xác nhận đánh giá: ${overrideValue}`
                    : 'Dùng lại đánh giá AI'
                  : (ACTION_TEXT[e.action] ?? e.action)}
                <span className="font-normal text-slate-500"> · {e.actor_type === 'USER' ? (e.user_name ?? 'Chuyên viên') : e.actor_type === 'AI' ? 'AI' : 'Hệ thống'}</span>
              </p>
              <p className="text-slate-400 tabular-nums">{formatDateTime(e.created_at)}</p>
              {!isFieldOverride && e.content && nodeText(e.content) && (
                <p className="text-slate-600 line-clamp-3">{nodeText(e.content)}</p>
              )}
              {e.comment && <p className="text-slate-600 italic">“{e.comment}”</p>}
            </li>
          )
        })}
      </ul>
    </aside>
  )
}
