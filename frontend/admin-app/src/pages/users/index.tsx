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
import { ArrowLeft, RefreshCw, UserPlus, Users } from 'lucide-react'
import { Link } from 'react-router'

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
    <div className="min-h-screen bg-zinc-950 text-zinc-100">
      <div className="max-w-7xl mx-auto px-6 py-8 space-y-6">

        {/* ── Header ── */}
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div>
            <Link
              to="/dashboard"
              className="inline-flex items-center gap-1.5 text-xs text-emerald-400 hover:underline mb-3"
            >
              <ArrowLeft className="w-3.5 h-3.5" />
              Về Dashboard
            </Link>
            <div className="flex items-center gap-3">
              <div className="p-2.5 rounded-lg bg-zinc-800 text-emerald-400">
                <Users className="w-5 h-5" />
              </div>
              <div>
                <h1 className="text-2xl font-bold leading-none">
                  Quản lý Định danh &amp; Phân quyền
                </h1>
                <p className="text-sm text-zinc-400 mt-1">
                  Tạo, chỉnh sửa và quản lý tài khoản Admin / Analyst
                </p>
              </div>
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
        <div className="bg-zinc-900 border border-zinc-800 rounded-xl p-4">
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
            <div className="bg-zinc-900 border border-zinc-800 rounded-xl">
              <EmptyState message="Không tìm thấy tài khoản nào khớp với bộ lọc." />
            </div>
          ) : (
            <UserTable
              users={users}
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
    { label: 'Tổng tài khoản', value: total, color: 'text-zinc-100' },
    { label: 'Admin', value: admins, color: 'text-amber-400' },
    { label: 'Analyst', value: analysts, color: 'text-blue-400' },
    { label: 'Hoạt động', value: active, color: 'text-emerald-400' },
    { label: 'Vô hiệu', value: inactive, color: 'text-red-400' },
  ]

  return (
    <div className="grid grid-cols-2 sm:grid-cols-5 gap-3">
      {stats.map((s) => (
        <div
          key={s.label}
          className="bg-zinc-900 border border-zinc-800 rounded-xl px-4 py-3 text-center"
        >
          <div className={`text-2xl font-bold ${s.color}`}>{s.value}</div>
          <div className="text-xs text-zinc-500 mt-0.5">{s.label}</div>
        </div>
      ))}
    </div>
  )
}
