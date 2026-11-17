/**
 * Thanh công cụ lọc + tìm kiếm cho trang quản lý user
 */

import { Search, X } from 'lucide-react'
import type { UserRole } from '@shared/index'
import type { ListUsersParams } from '@/services/usersService'

interface Props {
  filters: ListUsersParams
  onChange: (next: ListUsersParams) => void
}

export function UserFilterBar({ filters, onChange }: Props) {
  const hasFilters = filters.role || filters.is_active !== '' || filters.search

  return (
    <div className="flex flex-wrap gap-2 items-center">
      {/* Search */}
      <div className="relative flex-1 min-w-48">
        <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-muted pointer-events-none" />
        <input
          type="text"
          placeholder="Tìm theo tên đăng nhập hoặc email…"
          value={filters.search ?? ''}
          onChange={(e) => onChange({ ...filters, search: e.target.value || undefined, offset: 0 })}
          className="w-full pl-9 pr-3 py-2 rounded-lg bg-page border border-line text-sm text-heading placeholder:text-muted focus:outline-none focus:ring-2 focus:ring-brand/30 focus:border-brand transition"
        />
      </div>

      {/* Role filter */}
      <select
        value={filters.role ?? ''}
        onChange={(e) =>
          onChange({ ...filters, role: (e.target.value as UserRole) || undefined, offset: 0 })
        }
        className="px-3 py-2 rounded-lg bg-page border border-line text-sm text-heading focus:outline-none focus:ring-2 focus:ring-brand/30 focus:border-brand"
      >
        <option value="">Tất cả vai trò</option>
        <option value="ADMIN">Quản trị viên</option>
        <option value="ANALYST">Chuyên viên thẩm định</option>
      </select>

      {/* Status filter */}
      <select
        value={filters.is_active === undefined ? '' : String(filters.is_active)}
        onChange={(e) => {
          const v = e.target.value
          onChange({
            ...filters,
            is_active: v === '' ? undefined : v === 'true',
            offset: 0,
          })
        }}
        className="px-3 py-2 rounded-lg bg-page border border-line text-sm text-heading focus:outline-none focus:ring-2 focus:ring-brand/30 focus:border-brand"
      >
        <option value="">Tất cả trạng thái</option>
        <option value="true">Đang hoạt động</option>
        <option value="false">Bị vô hiệu hóa</option>
      </select>

      {/* Clear */}
      {hasFilters && (
        <button
          onClick={() => onChange({ offset: 0, limit: filters.limit })}
          className="flex items-center gap-1 px-3 py-2 rounded-lg text-sm text-muted hover:text-heading hover:bg-page transition-colors cursor-pointer"
        >
          <X className="w-4 h-4" />
          Xóa bộ lọc
        </button>
      )}
    </div>
  )
}

