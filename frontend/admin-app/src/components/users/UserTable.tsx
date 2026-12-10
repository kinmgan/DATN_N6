/**
 * Bảng danh sách user với các action: Edit / Reset Password / Delete
 */

import { KeyRound, Pencil, Trash2 } from 'lucide-react'
import { Badge } from '@/components/ui/primitives'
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
    <div className="editorial-panel overflow-x-auto">
      <table className="editorial-table text-left">
        <thead>
          <tr>
            <th className="text-center w-14">STT</th>
            <th>Tên đăng nhập</th>
            <th>Email</th>
            <th>Vai trò</th>
            <th>Trạng thái</th>
            <th>Ngày tạo</th>
            <th className="text-right">Thao tác</th>
          </tr>
        </thead>
        <tbody>
          {users.map((user, index) => {
            const stt = offset + index + 1
            return (
              <tr key={user.user_id}>
                <td className="text-center text-muted tabular-nums">
                  {stt}
                </td>

                <td className="font-medium text-heading">
                  {user.username}
                </td>

                <td className="text-body">{user.email}</td>

                <td className="text-[13px] text-body whitespace-nowrap">
                  {user.role === 'ADMIN' ? 'Quản trị viên' : 'Chuyên viên thẩm định'}
                </td>

                <td className="whitespace-nowrap">
                  {user.is_active ? (
                    <Badge variant="emerald">Hoạt động</Badge>
                  ) : (
                    <Badge variant="red">Vô hiệu</Badge>
                  )}
                </td>

                <td className="text-xs text-muted whitespace-nowrap tabular-nums">
                  {formatDate(user.created_at)}
                </td>

                <td>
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
