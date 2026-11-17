/**
 * Trang Quản lý Định danh & Phân quyền – Admin
 * URL: /users
 *
 * Chức năng CRUD đầy đủ:
 *   • [C] Tạo tài khoản mới (username, email, password, role)
 *   • [R] Xem danh sách, lọc, tìm kiếm, phân trang
 *   • [U] Chỉnh sửa thông tin (email, role, is_active)
 *   • [U] Đặt lại mật khẩu
 *   • [D] Xóa tài khoản
 *
 * Model: users (user_id, username, email, password_hash, role, is_active, created_at)
 * Role enum: ADMIN | ANALYST
 */

import { useCallback, useEffect, useState } from 'react'
import { RefreshCw, ShieldCheck, UserPlus } from 'lucide-react'

import type { ListUsersParams, UsersOut } from '@/services/usersService'
import { usersService } from '@/services/usersService'
import { Button, EmptyState, ErrorAlert, Spinner } from '@/components/ui/primitives'
import { CreateUserModal } from '@/components/users/CreateUserModal'
import { DeleteUserModal } from '@/components/users/DeleteUserModal'
import { EditUserModal } from '@/components/users/EditUserModal'
import { Pagination } from '@/components/users/Pagination'
import { ResetPasswordModal } from '@/components/users/ResetPasswordModal'
import { UserFilterBar } from '@/components/users/UserFilterBar'
import { UserTable } from '@/components/users/UserTable'

// ─── Kiểu Dialog đang mở ─────────────────────────────────────────────────────

type DialogState =
  | { type: 'create' }
  | { type: 'edit'; user: UsersOut }
  | { type: 'reset-password'; user: UsersOut }
  | { type: 'delete'; user: UsersOut }
  | null

// ─── Page component ───────────────────────────────────────────────────────────

export default function UsersManagementPage() {
  // ── State ──────────────────────────────────────────────────────────────────
  const [users, setUsers] = useState<UsersOut[]>([])
  const [total, setTotal] = useState(0)
  const [loading, setLoading] = useState(false)
  const [fetchError, setFetchError] = useState('')
  const [dialog, setDialog] = useState<DialogState>(null)

  const [filters, setFilters] = useState<ListUsersParams>({
    offset: 0,
    limit: 20,
  })

  // ── Fetch ──────────────────────────────────────────────────────────────────
  const fetchUsers = useCallback(async (params: ListUsersParams) => {
    setLoading(true)
    setFetchError('')
    try {
      const res = await usersService.list(params)
      setUsers(res.items)
      setTotal(res.total)
    } catch {
      setFetchError('Không thể tải danh sách tài khoản. Vui lòng thử lại.')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    fetchUsers(filters)
  }, [filters, fetchUsers])

  // ── Helpers ────────────────────────────────────────────────────────────────
  const refresh = () => fetchUsers(filters)
  const closeAndRefresh = () => {
    setDialog(null)
    refresh()
  }

  // ── Render ─────────────────────────────────────────────────────────────────
  return (
    <div className="space-y-6">

      {/* ── Header ── */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <div className="p-2.5 rounded-lg bg-surface border border-line text-brand">
            <ShieldCheck className="w-5 h-5" />
          </div>
          <div>
            <h1 className="text-2xl font-bold font-heading text-heading leading-none">
              Quản lý người dùng
            </h1>
            <p className="text-sm text-muted mt-1">
              Tạo, chỉnh sửa và quản lý tài khoản quản trị viên và chuyên viên thẩm định
            </p>
          </div>
        </div>

        <div className="flex items-center gap-2 shrink-0">
          <Button
            variant="outline"
            onClick={refresh}
            disabled={loading}
            title="Làm mới danh sách"
          >
            <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
            <span className="hidden sm:inline">Làm mới</span>
          </Button>
          <Button onClick={() => setDialog({ type: 'create' })}>
            <UserPlus className="w-4 h-4" />
            Tạo tài khoản
          </Button>
        </div>
      </div>

      {/* ── Stats summary ── */}
      <StatsBar users={users} total={total} />

      {/* ── Filter bar ── */}
      <div className="bg-surface border border-line rounded-xl p-4">
        <UserFilterBar filters={filters} onChange={setFilters} />
      </div>

      {/* ── Error ── */}
      {fetchError && <ErrorAlert message={fetchError} />}

      {/* ── Table ── */}
      <div className="space-y-4">
        {loading ? (
          <div className="flex justify-center py-16">
            <Spinner className="w-8 h-8" />
          </div>
        ) : users.length === 0 ? (
          <div className="bg-surface border border-line rounded-xl">
            <EmptyState message="Không tìm thấy tài khoản nào khớp với bộ lọc." />
          </div>
        ) : (
          <UserTable
            users={users}
            offset={filters.offset ?? 0}
            onEdit={(user) => setDialog({ type: 'edit', user })}
            onResetPassword={(user) => setDialog({ type: 'reset-password', user })}
            onDelete={(user) => setDialog({ type: 'delete', user })}
          />
        )}

        <Pagination
          total={total}
          offset={filters.offset ?? 0}
          limit={filters.limit ?? 20}
          onPageChange={(newOffset) => setFilters((f) => ({ ...f, offset: newOffset }))}
        />
      </div>

      {/* ── Modals ── */}
      {dialog?.type === 'create' && (
        <CreateUserModal onClose={() => setDialog(null)} onCreated={closeAndRefresh} />
      )}
      {dialog?.type === 'edit' && (
        <EditUserModal
          user={dialog.user}
          onClose={() => setDialog(null)}
          onUpdated={closeAndRefresh}
        />
      )}
      {dialog?.type === 'reset-password' && (
        <ResetPasswordModal
          user={dialog.user}
          onClose={() => setDialog(null)}
          onDone={closeAndRefresh}
        />
      )}
      {dialog?.type === 'delete' && (
        <DeleteUserModal
          user={dialog.user}
          onClose={() => setDialog(null)}
          onDeleted={closeAndRefresh}
        />
      )}
    </div>
  )
}

// ─── Stats summary bar ────────────────────────────────────────────────────────

function StatsBar({ users, total }: { users: UsersOut[]; total: number }) {
  const admins = users.filter((u) => u.role === 'ADMIN').length
  const analysts = users.filter((u) => u.role === 'ANALYST').length
  const active = users.filter((u) => u.is_active).length
  const inactive = users.filter((u) => !u.is_active).length

  const stats = [
    { label: 'Tổng tài khoản', value: total, color: 'text-heading' },
    { label: 'Quản trị viên', value: admins, color: 'text-brand' },
    { label: 'Chuyên viên', value: analysts, color: 'text-body' },
    { label: 'Hoạt động', value: active, color: 'text-heading' },
    { label: 'Vô hiệu', value: inactive, color: 'text-muted' },
  ]

  return (
    <div className="grid grid-cols-2 sm:grid-cols-5 gap-3">
      {stats.map((s) => (
        <div
          key={s.label}
          className="bg-surface border border-line rounded-xl px-4 py-3 text-center"
        >
          <div className={`text-2xl font-bold ${s.color}`}>{s.value}</div>
          <div className="text-xs text-muted mt-0.5">{s.label}</div>
        </div>
      ))}
    </div>
  )
}
