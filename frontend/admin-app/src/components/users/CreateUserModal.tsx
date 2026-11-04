/**
 * Modal tạo tài khoản người dùng mới
 * Fields: username, email, password, role (ADMIN | ANALYST)
 */

import { useState } from 'react'
import type { UserRole } from '@shared/index'
import { usersService, type UserCreateRequest } from '@/services/usersService'
import { Button, ErrorAlert, Input, Modal, Select } from '@/components/ui/primitives'

interface Props {
  onClose: () => void
  onCreated: () => void
}

interface FormState {
  username: string
  email: string
  password: string
  role: UserRole
}

interface FormErrors {
  username?: string
  email?: string
  password?: string
}

function validate(form: FormState): FormErrors {
  const errors: FormErrors = {}
  if (form.username.trim().length < 3) errors.username = 'Tối thiểu 3 ký tự'
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(form.email)) errors.email = 'Email không hợp lệ'
  if (form.password.length < 8) errors.password = 'Tối thiểu 8 ký tự'
  return errors
}

export function CreateUserModal({ onClose, onCreated }: Props) {
  const [form, setForm] = useState<FormState>({
    username: '',
    email: '',
    password: '',
    role: 'ANALYST',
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
      const payload: UserCreateRequest = {
        username: form.username.trim(),
        email: form.email.trim(),
        password: form.password,
        role: form.role,
      }
      await usersService.create(payload)
      onCreated()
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
    <Modal title="Tạo tài khoản mới" onClose={onClose}>
      <div className="space-y-4">
        {apiError && <ErrorAlert message={apiError} />}

        <Input
          label="Tên đăng nhập *"
          placeholder="vd: analyst_nguyen"
          value={form.username}
          onChange={(e) => set('username', e.target.value)}
          error={errors.username}
          autoFocus
        />

        <Input
          label="Email *"
          type="email"
          placeholder="vd: nguyen@bank.vn"
          value={form.email}
          onChange={(e) => set('email', e.target.value)}
          error={errors.email}
        />

        <Input
          label="Mật khẩu *"
          type="password"
          placeholder="Tối thiểu 8 ký tự"
          value={form.password}
          onChange={(e) => set('password', e.target.value)}
          error={errors.password}
        />

        <Select
          label="Vai trò *"
          value={form.role}
          onChange={(e) => set('role', e.target.value as UserRole)}
        >
          <option value="ANALYST">ANALYST – Chuyên viên thẩm định</option>
          <option value="ADMIN">ADMIN – Quản trị viên</option>
        </Select>

        <div className="flex justify-end gap-2 pt-2">
          <Button variant="outline" onClick={onClose} disabled={loading}>
            Hủy
          </Button>
          <Button onClick={handleSubmit} loading={loading}>
            Tạo tài khoản
          </Button>
        </div>
      </div>
    </Modal>
  )
}
