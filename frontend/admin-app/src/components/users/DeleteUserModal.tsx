/**
 * Modal xác nhận xóa user
 */

import { useState } from 'react'
import { AlertTriangle } from 'lucide-react'
import type { UsersOut } from '@/services/usersService'
import { usersService } from '@/services/usersService'
import { Button, ErrorAlert, Modal } from '@/components/ui/primitives'

interface Props {
  user: UsersOut
  onClose: () => void
  onDeleted: () => void
}

export function DeleteUserModal({ user, onClose, onDeleted }: Props) {
  const [loading, setLoading] = useState(false)
  const [apiError, setApiError] = useState('')

  const handleDelete = async () => {
    setApiError('')
    setLoading(true)
    try {
      await usersService.delete(user.user_id)
      onDeleted()
    } catch (err: unknown) {
      const msg =
        (err as { response?: { data?: { error?: { message?: string } } } })?.response?.data?.error
          ?.message ?? 'Có lỗi xảy ra, vui lòng thử lại'
      setApiError(msg)
      setLoading(false)
    }
  }

  return (
    <Modal title="Xác nhận xóa tài khoản" onClose={onClose}>
      <div className="space-y-4">
        {apiError && <ErrorAlert message={apiError} />}

        <div className="flex gap-3 p-4 rounded-lg bg-red-950/50 border border-red-900">
          <AlertTriangle className="w-5 h-5 text-red-400 shrink-0 mt-0.5" />
          <div className="text-sm text-red-300 space-y-1">
            <p>
              Bạn sắp xóa vĩnh viễn tài khoản{' '}
              <strong className="text-red-100">{user.username}</strong> ({user.email}).
            </p>
            <p>Thao tác này không thể hoàn tác.</p>
          </div>
        </div>

        <div className="flex justify-end gap-2 pt-2">
          <Button variant="outline" onClick={onClose} disabled={loading}>
            Hủy
          </Button>
          <Button variant="danger" onClick={handleDelete} loading={loading}>
            Xóa tài khoản
          </Button>
        </div>
      </div>
    </Modal>
  )
}
