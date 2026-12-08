import { CheckCircle2, X, XCircle } from 'lucide-react'
import type { ToastState } from '@/hooks/useToast'

export function Toast({ toast, onClose }: { toast: ToastState | null; onClose: () => void }) {
  if (!toast) return null
  const ok = toast.type === 'success'
  return (
    <div
      role="status"
      className={`fixed top-4 right-4 z-[60] flex items-start gap-2.5 max-w-sm rounded-lg border px-4 py-3 text-sm shadow-lg ${
        ok ? 'bg-page border-brand/40 text-heading' : 'bg-red-50 border-red-200 text-red-700'
      }`}
    >
      {ok ? (
        <CheckCircle2 className="w-4 h-4 mt-0.5 text-brand shrink-0" />
      ) : (
        <XCircle className="w-4 h-4 mt-0.5 shrink-0" />
      )}
      <span className="flex-1">{toast.message}</span>
      <button type="button" onClick={onClose} className="cursor-pointer opacity-60 hover:opacity-100">
        <X className="w-4 h-4" />
      </button>
    </div>
  )
}
