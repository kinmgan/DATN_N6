import {
  ClipboardList,
  Database,
  FileText,
  Gauge,
  LayoutDashboard,
  LogOut,
  ScrollText,
  ShieldCheck,
} from 'lucide-react'
import { Link, useLocation, useNavigate } from 'react-router'
import { useAuthStore } from '@/stores/auth.store'

interface NavItem {
  name: string
  path: string
  icon: React.ComponentType<{ className?: string }>
}

const NAV_ITEMS: NavItem[] = [
  {
    name: 'Tổng quan',
    path: '/dashboard',
    icon: LayoutDashboard,
  },
  {
    name: 'Hồ sơ vay',
    path: '/applications',
    icon: FileText,
  },
  {
    name: 'Kho tri thức',
    path: '/knowledge',
    icon: Database,
  },
  {
    name: 'Template thẩm định',
    path: '/appraisal-templates',
    icon: ClipboardList,
  },
  {
    name: 'Quản lý người dùng',
    path: '/users',
    icon: ShieldCheck,
  },
  {
    name: 'Hiệu năng AI',
    path: '/performance',
    icon: Gauge,
  },
  {
    name: 'Nhật ký kiểm toán',
    path: '/audit',
    icon: ScrollText,
  },
]

export function AdminSidebar() {
  const location = useLocation()
  const navigate = useNavigate()
  const logout = useAuthStore((s) => s.logout)

  function handleLogout() {
    logout()
    navigate('/login', { replace: true })
  }

  return (
    <aside className="theme-teal w-60 bg-surface flex flex-col shrink-0 sticky top-0 h-screen select-none">
      {/* Brand / Logo Header */}
      <div className="pt-7 pb-5 px-6 shrink-0">
        <Link to="/dashboard" className="inline-block focus:outline-none">
          <div className="text-lg font-semibold font-heading text-heading tracking-tight leading-none">
            Credit AI
          </div>
          <div className="text-[10.5px] uppercase tracking-[0.18em] text-muted/75 mt-1.5">
            Admin Portal
          </div>
        </Link>
      </div>

      {/* Nav List — Mục đang chọn ăn liền sang nền trang chính giống bản mẫu */}
      <nav className="flex-1 py-2 pl-3 pr-0 space-y-1 overflow-y-auto">
        {NAV_ITEMS.map((item) => {
          const isActive = location.pathname.startsWith(item.path)
          const Icon = item.icon
          return (
            <Link
              key={item.path}
              to={item.path}
              className={`flex items-center gap-3 pl-4 pr-4 py-2.5 text-[13.5px] transition-all ${
                isActive
                  ? 'rounded-l-2xl bg-[#f6f8f9] text-[#0f2d3b] font-semibold shadow-[-4px_2px_10px_rgba(10,30,40,0.10)]'
                  : 'mr-3 rounded-xl text-body/85 hover:text-heading hover:bg-platinum/25 font-medium'
              }`}
            >
              <Icon
                className={`w-[18px] h-[18px] stroke-[1.8] shrink-0 ${
                  isActive ? 'text-[#1b475d]' : 'text-muted/85'
                }`}
              />
              <span>{item.name}</span>
            </Link>
          )
        })}
      </nav>

      {/* Đăng xuất ở cuối Sidebar giống bản mẫu */}
      <div className="p-3 shrink-0">
        <button
          type="button"
          onClick={handleLogout}
          className="w-full flex items-center gap-3 px-4 py-2.5 rounded-xl text-[13.5px] font-medium text-body/80 hover:text-heading hover:bg-platinum/25 transition-colors cursor-pointer"
        >
          <LogOut className="w-[18px] h-[18px] stroke-[1.8] text-muted/85 shrink-0" />
          <span>Đăng xuất</span>
        </button>
      </div>
    </aside>
  )
}
