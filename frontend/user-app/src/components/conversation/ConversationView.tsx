import { useState } from 'react'
import type { WorkspaceListItem } from '@/services/workspaceService'

interface ConversationViewProps {
  workspace: WorkspaceListItem | null
}

export function ConversationView({ workspace }: ConversationViewProps) {
  const [createdChat, setCreatedChat] = useState(false)

  if (!workspace) {
    return (
      <div className="flex-1 flex items-center justify-center bg-white text-slate-400 text-sm">
        Vui lòng chọn một workspace để làm việc.
      </div>
    )
  }

  return (
    <main className="flex-1 flex flex-col bg-white h-full overflow-hidden">
      {/* Top Section matching sketch: {application_id} and [+ Tạo hội thoại] */}
      <div className="p-6 border-b border-slate-200">
        <div className="text-sm font-mono font-semibold text-slate-800 break-all mb-4">
          {workspace.credit_application_id}
        </div>

        <button
          type="button"
          onClick={() => setCreatedChat(true)}
          className="px-4 py-2 rounded-lg border border-slate-400 bg-white hover:bg-slate-50 text-xs font-medium text-slate-800 transition shadow-xs"
        >
          + Tạo hội thoại
        </button>
      </div>

      {/* Center content matching sketch: "Chưa có cuộc hội thoại nào" */}
      <div className="flex-1 flex flex-col items-center justify-center p-6 text-center select-none">
        {createdChat ? (
          <div className="max-w-md p-6 rounded-xl border border-blue-200 bg-blue-50/50 text-center animate-in fade-in">
            <p className="text-sm font-semibold text-blue-900 mb-1">Hội thoại mới</p>
            <p className="text-xs text-slate-600">
              Đã sẵn sàng cho thẩm định hồ sơ{' '}
              <span className="font-mono text-blue-800 font-bold">{workspace.credit_application_id}</span>
            </p>
          </div>
        ) : (
          <div className="text-slate-500 text-sm font-medium">
            Chưa có cuộc hội thoại nào
          </div>
        )}
      </div>
    </main>
  )
}

