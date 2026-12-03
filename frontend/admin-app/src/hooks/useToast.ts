import { useCallback, useEffect, useState } from 'react'

export interface ToastState {
  type: 'success' | 'error'
  message: string
}

/** Toast đơn giản, tự ẩn sau vài giây (admin-app chưa có thư viện toast) */
export function useToast(durationMs = 4000) {
  const [toast, setToast] = useState<ToastState | null>(null)

  useEffect(() => {
    if (!toast) return
    const timer = window.setTimeout(() => setToast(null), durationMs)
    return () => window.clearTimeout(timer)
  }, [toast, durationMs])

  const showSuccess = useCallback((message: string) => setToast({ type: 'success', message }), [])
  const showError = useCallback((message: string) => setToast({ type: 'error', message }), [])
  const dismiss = useCallback(() => setToast(null), [])

  return { toast, showSuccess, showError, dismiss }
}
