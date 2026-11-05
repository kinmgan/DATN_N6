/**
 * Modal chỉnh sửa thông tin user: email, role, is_active
 * Không cho phép đổi username (unique constraint + audit trail)
 */

import { useState } from 'react'
import type { UserRole } from '@shared/index'
import type { UsersOut } from '@/services/usersService'
import { usersService } from '@/services/usersService'
import { Button, ErrorAlert, Input, Modal, Select } from '@/components/ui/primitives'

interface Props {
  user: UsersOut
  onClose: () => void
  onUpdated: () => void
}

interface FormState {
  email: string
  role: UserRole
  is_active: boolean
}

interface FormErrors {
  email?: string
}

function validate(form: FormState): FormErrors {
  const errors: FormErrors = {}
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(form.email)) errors.email = 'Email không hợp lệ'
  return errors
}

export function EditUserModal({ user, onClose, onUpdated }: Props) {
  const [form, setForm] = useState<FormState>({
    email: user.email,
    role: user.role,
    is_active: user.is_active,
  })
  const [errors, setErrors] = useState<FormErrors>({})
  const [loading, setLoading] = useState(false)
  const [apiError, setApiError] = useState('')

  const set = <K extends keyof FormState>(key: K, value: FormState[K]) =>
    setForm((prev) => ({ ...prev, [key]: value }))

  const handleSubmit = async () => {
    const errs = validate(form)
    if (Object.keys(errs).length > 0) {
      setErrors(errs)
      return
    }
    setErrors({})
    setApiError('')
    setLoading(true)
    try {
      await usersService.update(user.user_id, {
        email: form.email.trim(),
        role: form.role,
        is_active: form.is_active,
      })
      onUpdated()
    } catch (err: unknown) {
      const msg =
        (err as { response?: { data?: { error?: { message?: string } } } })?.response?.data?.error
          ?.message ?? 'Có lỗi xảy ra, vui lòng thử lại'
      setApiError(msg)
    } finally {
      setLoading(false)
    }
  }

  return (
    <Modal title={`Chỉnh sửa – ${user.username}`} onClose={onClose}>
      <div className="space-y-4">
        {apiError && <ErrorAlert message={apiError} />}

        {/* Username chỉ hiển thị, không cho sửa */}
        <div className="space-y-1">
          <label className="block text-xs font-medium text-zinc-400">Tên đăng nhập</label>
          <div className="px-3 py-2 rounded-lg bg-zinc-800/60 border border-zinc-700 text-sm text-zinc-500 select-none">
            {user.username}
          </div>
        </div>

        <Input
          label="Email *"
          type="email"
          value={form.email}
          onChange={(e) => set('email', e.target.value)}
          error={errors.email}
        />

        <Select
          label="Vai trò *"
          value={form.role}
          onChange={(e) => set('role', e.target.value as UserRole)}
        >
          <option value="ANALYST">ANALYST – Chuyên viên thẩm định</option>
          <option value="ADMIN">ADMIN – Quản trị viên</option>
        </Select>

        <div className="flex items-center gap-3">
          <label className="relative inline-flex items-center cursor-pointer">
            <input
              type="checkbox"
              className="sr-only peer"
              checked={form.is_active}
              onChange={(e) => set('is_active', e.target.checked)}
            />
            <div className="w-10 h-5 bg-zinc-700 peer-focus:ring-2 peer-focus:ring-emerald-500 rounded-full peer peer-checked:bg-emerald-600 after:content-[''] after:absolute after:top-[2px] after:left-[2px] after:bg-white after:rounded-full after:h-4 after:w-4 after:transition-all peer-checked:after:translate-x-5" />
          </label>
          <span className="text-sm text-zinc-300">
            {form.is_active ? 'Tài khoản đang hoạt động' : 'Tài khoản bị vô hiệu hóa'}
          </span>
        </div>

        <div className="flex justify-end gap-2 pt-2">
          <Button variant="outline" onClick={onClose} disabled={loading}>
            Hủy
          </Button>
          <Button onClick={handleSubmit} loading={loading}>
            Lưu thay đổi
          </Button>
        </div>
      </div>
    </Modal>
  )
}
