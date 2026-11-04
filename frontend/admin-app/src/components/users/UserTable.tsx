/**
 * Bảng danh sách user với các action: Edit / Reset Password / Delete
 */

import { KeyRound, Pencil, Trash2 } from 'lucide-react'
import type { UsersOut } from '@/services/usersService'
import { Badge } from '@/components/ui/primitives'

interface Props {
  users: UsersOut[]
  onEdit: (user: UsersOut) => void
  onResetPassword: (user: UsersOut) => void
  onDelete: (user: UsersOut) => void
}

function roleBadgeVariant(role: string) {
  return role === 'ADMIN' ? 'amber' : 'blue'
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

export function UserTable({ users, onEdit, onResetPassword, onDelete }: Props) {
  return (
    <div className="overflow-x-auto rounded-xl border border-zinc-800">
      <table className="w-full text-sm">
        <thead>
          <tr className="bg-zinc-900 text-zinc-400 text-xs uppercase tracking-wider border-b border-zinc-800">
            <th className="px-4 py-3 text-left">Tên đăng nhập</th>
            <th className="px-4 py-3 text-left">Email</th>
            <th className="px-4 py-3 text-left">Vai trò</th>
            <th className="px-4 py-3 text-left">Trạng thái</th>
            <th className="px-4 py-3 text-left">Ngày tạo</th>
            <th className="px-4 py-3 text-right">Thao tác</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-zinc-800/60">
          {users.map((user) => (
            <tr
              key={user.user_id}
              className="bg-zinc-900/50 hover:bg-zinc-800/40 transition-colors"
            >
              {/* Username */}
              <td className="px-4 py-3 font-medium text-zinc-100">
                {user.username}
                <div className="text-xs text-zinc-500 font-normal mt-0.5 font-mono truncate max-w-[180px]">
                  {user.user_id}
                </div>
              </td>

              {/* Email */}
              <td className="px-4 py-3 text-zinc-300">{user.email}</td>

              {/* Role */}
              <td className="px-4 py-3">
                <Badge variant={roleBadgeVariant(user.role)}>{user.role}</Badge>
              </td>

              {/* Status */}
              <td className="px-4 py-3">
                {user.is_active ? (
                  <Badge variant="emerald">Hoạt động</Badge>
                ) : (
                  <Badge variant="red">Vô hiệu</Badge>
                )}
              </td>

              {/* Created at */}
              <td className="px-4 py-3 text-zinc-400 whitespace-nowrap">
                {formatDate(user.created_at)}
              </td>

              {/* Actions */}
              <td className="px-4 py-3">
                <div className="flex items-center justify-end gap-1">
                  <ActionBtn
                    title="Chỉnh sửa thông tin"
                    onClick={() => onEdit(user)}
                    icon={<Pencil className="w-4 h-4" />}
                    colorClass="hover:text-emerald-400"
                  />
                  <ActionBtn
                    title="Đặt lại mật khẩu"
                    onClick={() => onResetPassword(user)}
                    icon={<KeyRound className="w-4 h-4" />}
                    colorClass="hover:text-amber-400"
                  />
                  <ActionBtn
                    title="Xóa tài khoản"
                    onClick={() => onDelete(user)}
                    icon={<Trash2 className="w-4 h-4" />}
                    colorClass="hover:text-red-400"
                  />
                </div>
              </td>
            </tr>
          ))}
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
      className={`p-1.5 rounded-md text-zinc-500 ${colorClass} hover:bg-zinc-700/50 transition-colors`}
    >
      {icon}
    </button>
  )
}

