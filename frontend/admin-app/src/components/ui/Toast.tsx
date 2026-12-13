import { CheckCircle2, X, XCircle } from 'lucide-react'
import type { ToastState } from '@/hooks/useToast'

interface ToastProps {
  toast: ToastState | null
  onDismiss: () => void
}

/** Toast cố định góc trên bên phải, tự ẩn do useToast quản lý. */
export function Toast({ toast, onDismiss }: ToastProps) {
  if (!toast) return null
  const isSuccess = toast.type === 'success'
  return (
    <div
      role="status"
      aria-live="polite"
      className={`fixed top-5 right-5 z-[60] max-w-sm flex items-start gap-2.5 rounded-xl border px-4 py-3 text-xs font-medium shadow-lg animate-in fade-in slide-in-from-right-4 duration-200 ${
        isSuccess
          ? 'bg-[#ecfdf5] border-[#a7f3d0] text-[#047857]'
          : 'bg-[#fff1f2] border-[#fecdd3] text-[#be123c]'
      }`}
    >
      {isSuccess ? (
        <CheckCircle2 className="w-4 h-4 shrink-0 mt-px" />
      ) : (
        <XCircle className="w-4 h-4 shrink-0 mt-px" />
      )}
      <span className="flex-1">{toast.message}</span>
      <button type="button" onClick={onDismiss} className="opacity-60 hover:opacity-100 cursor-pointer" title="Đóng">
        <X className="w-3.5 h-3.5" />
      </button>
    </div>
  )
}
