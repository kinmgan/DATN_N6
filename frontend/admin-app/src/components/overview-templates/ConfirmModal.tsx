import { useState } from 'react'
import { AlertTriangle } from 'lucide-react'
import { Button, ErrorAlert, Modal } from '@/components/ui/primitives'

interface Props {
  title: string
  confirmLabel: string
  tone?: 'danger' | 'primary'
  children: React.ReactNode
  /** Ném lỗi (Error có message) để hiển thị trong hộp thoại; thành công thì tự đóng ở nơi gọi */
  onConfirm: () => Promise<void>
  onClose: () => void
  describeError: (err: unknown) => string
}

/** Hộp xác nhận dùng chung cho Xóa / Kích hoạt */
export function ConfirmModal({
  title,
  confirmLabel,
  tone = 'danger',
  children,
  onConfirm,
  onClose,
  describeError,
}: Props) {
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  const handle = async () => {
    setError('')
    setLoading(true)
    try {
      await onConfirm()
    } catch (err: unknown) {
      setError(describeError(err))
      setLoading(false)
    }
  }

  const danger = tone === 'danger'
  return (
    <Modal title={title} onClose={onClose}>
      <div className="space-y-4">
        {error && <ErrorAlert message={error} />}
        <div
          className={`flex gap-3 p-4 rounded-lg border ${
            danger ? 'bg-red-50 border-red-200' : 'bg-surface border-line'
          }`}
        >
          <AlertTriangle
            className={`w-5 h-5 shrink-0 mt-0.5 ${danger ? 'text-red-600' : 'text-brand'}`}
          />
          <div className={`text-sm space-y-1 ${danger ? 'text-red-700' : 'text-body'}`}>{children}</div>
        </div>
        <div className="flex justify-end gap-2 pt-2">
          <Button variant="outline" onClick={onClose} disabled={loading}>
            Hủy
          </Button>
          <Button variant={danger ? 'danger' : 'primary'} onClick={handle} loading={loading}>
            {confirmLabel}
          </Button>
        </div>
      </div>
    </Modal>
  )
}
