/**
 * Bảng danh sách user với các action: Edit / Reset Password / Delete
 */

import { KeyRound, Pencil, Trash2 } from 'lucide-react'
import type { UsersOut } from '@/services/usersService'

interface Props {
  users: UsersOut[]
  offset?: number
  onEdit: (user: UsersOut) => void
  onResetPassword: (user: UsersOut) => void
  onDelete: (user: UsersOut) => void
}

function formatDate(iso: string) {
  return new Date(iso).toLocaleString('vi-VN', {
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  })
}

export function UserTable({ users, offset = 0, onEdit, onResetPassword, onDelete }: Props) {
  return (
    <div className="overflow-x-auto rounded-xl border border-line bg-page">
      <table className="w-full text-sm">
        <thead>
          <tr className="bg-surface text-muted text-xs uppercase tracking-wider border-b border-line">
            <th className="px-4 py-3 text-center w-16">STT</th>
            <th className="px-4 py-3 text-left">Tên đăng nhập</th>
            <th className="px-4 py-3 text-left">Email</th>
            <th className="px-4 py-3 text-left">Vai trò</th>
            <th className="px-4 py-3 text-left">Trạng thái</th>
            <th className="px-4 py-3 text-left">Ngày tạo</th>
            <th className="px-4 py-3 text-right">Thao tác</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-line">
          {users.map((user, index) => {
            const stt = offset + index + 1
            return (
              <tr
                key={user.user_id}
                className="bg-page hover:bg-surface transition-colors"
              >
                {/* STT */}
                <td className="px-4 py-3 text-center text-muted font-medium">
                  {stt}
                </td>

                {/* Username */}
                <td className="px-4 py-3 font-medium text-heading">
                  {user.username}
                </td>

                {/* Email */}
                <td className="px-4 py-3 text-body">{user.email}</td>

                {/* Role */}
                <td className="px-4 py-3 text-body">
                  {user.role === 'ADMIN' ? 'Quản trị viên' : 'Chuyên viên thẩm định'}
                </td>

                {/* Status */}
                <td className="px-4 py-3 text-body">
                  {user.is_active ? 'Hoạt động' : 'Vô hiệu'}
                </td>

                {/* Created at */}
                <td className="px-4 py-3 text-muted whitespace-nowrap">
                  {formatDate(user.created_at)}
                </td>

                {/* Actions */}
                <td className="px-4 py-3">
                  <div className="flex items-center justify-end gap-1">
                    <ActionBtn
                      title="Chỉnh sửa thông tin"
                      onClick={() => onEdit(user)}
                      icon={<Pencil className="w-4 h-4" />}
                      colorClass="hover:text-brand"
                    />
                    <ActionBtn
                      title="Đặt lại mật khẩu"
                      onClick={() => onResetPassword(user)}
                      icon={<KeyRound className="w-4 h-4" />}
                      colorClass="hover:text-brand"
                    />
                    <ActionBtn
                      title="Xóa tài khoản"
                      onClick={() => onDelete(user)}
                      icon={<Trash2 className="w-4 h-4" />}
                      colorClass="hover:text-red-600"
                    />
                  </div>
                </td>
              </tr>
            )
          })}
        </tbody>
      </table>
    </div>
  )
}

function ActionBtn({
  title,
  onClick,
  icon,
  colorClass,
}: {
  title: string
  onClick: () => void
  icon: React.ReactNode
  colorClass: string
}) {
  return (
    <button
      title={title}
      onClick={onClick}
      className={`p-1.5 rounded-md text-muted ${colorClass} hover:bg-surface transition-colors cursor-pointer`}
    >
      {icon}
    </button>
  )
}
