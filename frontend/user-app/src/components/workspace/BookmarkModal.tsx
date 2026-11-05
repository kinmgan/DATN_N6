import { Bookmark, X } from 'lucide-react'

interface BookmarkModalProps {
  isOpen: boolean
  onClose: () => void
  workspaceTitle?: string
}

export function BookmarkModal({ isOpen, onClose, workspaceTitle }: BookmarkModalProps) {
  if (!isOpen) return null

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50 backdrop-blur-xs animate-in fade-in">
      <div className="w-full max-w-md bg-white border border-slate-200 rounded-xl shadow-xl overflow-hidden">
        <div className="flex items-center justify-between px-5 py-4 border-b border-slate-100">
          <div className="flex items-center gap-2">
            <div className="p-1.5 rounded-lg bg-blue-50 text-blue-600">
              <Bookmark className="w-4 h-4" />
            </div>
            <h3 className="font-semibold text-slate-800 text-sm">Danh sách Bookmark</h3>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="p-1 rounded-lg text-slate-400 hover:text-slate-600 hover:bg-slate-100 transition"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        <div className="p-6 text-center">
          <Bookmark className="w-10 h-10 text-slate-300 mx-auto mb-3" />
          <p className="text-sm font-medium text-slate-700">Chưa có bookmark nào</p>
          <p className="text-xs text-slate-400 mt-1">
            {workspaceTitle ? `Trong hồ sơ ${workspaceTitle}` : 'Không có ghi chú đánh dấu nào được lưu.'}
          </p>
        </div>

        <div className="px-5 py-3 bg-slate-50 border-t border-slate-100 flex justify-end">
          <button
            type="button"
            onClick={onClose}
            className="px-4 py-1.5 text-xs font-medium rounded-lg bg-slate-200 text-slate-700 hover:bg-slate-300 transition"
          >
            Đóng
          </button>
        </div>
      </div>
    </div>
  )
}

