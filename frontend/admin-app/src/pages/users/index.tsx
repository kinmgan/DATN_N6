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
import { CheckCircle2, RefreshCw, ShieldCheck, UserCheck, UserPlus, Users, UserX } from 'lucide-react'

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
    <div className="max-w-7xl mx-auto space-y-6">

      {/* ── Header ── */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <h1 className="text-[22px] font-semibold font-heading text-heading tracking-tight">
          Quản lý người dùng
        </h1>

        <div className="flex items-center gap-2 shrink-0">
          <Button
            variant="outline"
            onClick={refresh}
            disabled={loading}
            title="Làm mới danh sách"
            className="px-3"
          >
            <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
          </Button>
          <Button onClick={() => setDialog({ type: 'create' })}>
            <UserPlus className="w-4 h-4" />
            Tạo tài khoản
          </Button>
        </div>
      </div>

      {/* ── Stats summary ── */}
      <StatsBar users={users} total={total} filters={filters} onFilterChange={setFilters} />

      {/* ── Filter bar (dạng pill không bọc khung) ── */}
      <UserFilterBar filters={filters} onChange={setFilters} />

      {/* ── Error ── */}
      {fetchError && <ErrorAlert message={fetchError} />}

      {/* ── Table ── */}
      <div className="space-y-4">
        {loading ? (
          <div className="flex justify-center py-16">
            <Spinner className="w-8 h-8" />
          </div>
        ) : users.length === 0 ? (
          <div className="editorial-panel">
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

function StatsBar({
  users,
  total,
  filters,
  onFilterChange,
}: {
  users: UsersOut[]
  total: number
  filters: ListUsersParams
  onFilterChange: (next: ListUsersParams) => void
}) {
  const admins = users.filter((u) => u.role === 'ADMIN').length
  const analysts = users.filter((u) => u.role === 'ANALYST').length
  const active = users.filter((u) => u.is_active).length
  const inactive = users.filter((u) => !u.is_active).length

  const isAll = !filters.role && (filters.is_active === undefined || filters.is_active === '')

  const stats = [
    {
      label: 'Tổng tài khoản',
      value: total,
      icon: Users,
      active: isAll,
      onClick: () => onFilterChange({ ...filters, role: '', is_active: '', offset: 0 }),
    },
    {
      label: 'Chuyên viên',
      value: analysts,
      icon: UserCheck,
      active: filters.role === 'ANALYST',
      onClick: () =>
        onFilterChange({
          ...filters,
          role: filters.role === 'ANALYST' ? '' : 'ANALYST',
          offset: 0,
        }),
    },
    {
      label: 'Quản trị viên',
      value: admins,
      icon: ShieldCheck,
      active: filters.role === 'ADMIN',
      onClick: () =>
        onFilterChange({
          ...filters,
          role: filters.role === 'ADMIN' ? '' : 'ADMIN',
          offset: 0,
        }),
    },
    {
      label: 'Đang hoạt động',
      value: active,
      icon: CheckCircle2,
      active: filters.is_active === true,
      onClick: () =>
        onFilterChange({
          ...filters,
          is_active: filters.is_active === true ? '' : true,
          offset: 0,
        }),
    },
    {
      label: 'Tạm khóa',
      value: inactive,
      icon: UserX,
      active: filters.is_active === false,
      onClick: () =>
        onFilterChange({
          ...filters,
          is_active: filters.is_active === false ? '' : false,
          offset: 0,
        }),
    },
  ]

  return (
    <div className="grid grid-cols-2 sm:grid-cols-5 gap-3.5">
      {stats.map((s) => {
        const Icon = s.icon
        return (
          <button
            key={s.label}
            type="button"
            onClick={s.onClick}
            className={`text-left rounded-2xl px-4 py-4 border transition-all cursor-pointer flex items-start justify-between gap-2 ${
              s.active
                ? 'bg-surface-elevated border-brand ring-1 ring-brand/20 shadow-[0_4px_14px_rgba(27,71,93,0.08)]'
                : 'bg-surface-elevated border-[#d8e3df] hover:border-[#b5cbc4] shadow-[0_3px_12px_rgba(15,45,59,0.045)]'
            }`}
          >
            <div>
              <div className="text-[25px] leading-tight font-medium text-heading tabular-nums">{s.value}</div>
              <div className="text-[12.5px] text-body mt-1.5">{s.label}</div>
            </div>
            <Icon className="w-5 h-5 stroke-[1.6] text-heading/70 mt-0.5 shrink-0" />
          </button>
        )
      })}
    </div>
  )
}
