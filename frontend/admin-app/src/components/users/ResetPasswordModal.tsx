/**
 * Modal đặt lại mật khẩu cho user
 */

import { useState } from 'react'
import type { UsersOut } from '@/services/usersService'
import { usersService } from '@/services/usersService'
import { Button, ErrorAlert, Input, Modal } from '@/components/ui/primitives'

interface Props {
  user: UsersOut
  onClose: () => void
  onDone: () => void
}

export function ResetPasswordModal({ user, onClose, onDone }: Props) {
  const [newPassword, setNewPassword] = useState('')
  const [confirmPassword, setConfirmPassword] = useState('')
  const [errors, setErrors] = useState<{ newPassword?: string; confirmPassword?: string }>({})
  const [loading, setLoading] = useState(false)
  const [apiError, setApiError] = useState('')
  const [success, setSuccess] = useState(false)

  const validate = () => {
    const errs: typeof errors = {}
    if (newPassword.length < 8) errs.newPassword = 'Tối thiểu 8 ký tự'
    if (newPassword !== confirmPassword) errs.confirmPassword = 'Mật khẩu không khớp'
    return errs
  }

  const handleSubmit = async () => {
    const errs = validate()
    if (Object.keys(errs).length > 0) {
      setErrors(errs)
      return
    }
    setErrors({})
    setApiError('')
    setLoading(true)
    try {
      await usersService.resetPassword(user.user_id, { new_password: newPassword })
      setSuccess(true)
    } catch (err: unknown) {
      const msg =
        (err as { response?: { data?: { error?: { message?: string } } } })?.response?.data?.error
          ?.message ?? 'Có lỗi xảy ra, vui lòng thử lại'
      setApiError(msg)
    } finally {
      setLoading(false)
    }
  }

  if (success) {
    return (
      <Modal title="Đặt lại mật khẩu" onClose={onClose}>
        <div className="space-y-4 text-center py-4">
          <div className="inline-flex items-center justify-center w-14 h-14 rounded-full bg-emerald-950 border border-emerald-800">
            <span className="text-2xl">✓</span>
          </div>
          <p className="text-sm text-zinc-300">
            Mật khẩu của <strong className="text-zinc-100">{user.username}</strong> đã được đặt lại
            thành công.
          </p>
          <Button onClick={onDone} className="w-full justify-center">
            Đóng
          </Button>
        </div>
      </Modal>
    )
  }

  return (
    <Modal title={`Đặt lại mật khẩu – ${user.username}`} onClose={onClose}>
      <div className="space-y-4">
        {apiError && <ErrorAlert message={apiError} />}

        <Input
          label="Mật khẩu mới *"
          type="password"
          placeholder="Tối thiểu 8 ký tự"
          value={newPassword}
          onChange={(e) => setNewPassword(e.target.value)}
          error={errors.newPassword}
          autoFocus
        />

        <Input
          label="Xác nhận mật khẩu *"
          type="password"
          placeholder="Nhập lại mật khẩu mới"
          value={confirmPassword}
          onChange={(e) => setConfirmPassword(e.target.value)}
          error={errors.confirmPassword}
        />

        <div className="flex justify-end gap-2 pt-2">
          <Button variant="outline" onClick={onClose} disabled={loading}>
            Hủy
          </Button>
          <Button variant="danger" onClick={handleSubmit} loading={loading}>
            Đặt lại mật khẩu
          </Button>
        </div>
      </div>
    </Modal>
  )
}
