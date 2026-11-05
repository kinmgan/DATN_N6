import { Database, FileText, LayoutDashboard, Shield, Users } from 'lucide-react'
import { Link, useLocation } from 'react-router'

interface NavItem {
  name: string
  path: string
  icon: React.ComponentType<{ className?: string }>
}

const NAV_ITEMS: NavItem[] = [
  {
    name: 'Dashboard',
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
    name: 'Người dùng',
    path: '/users',
    icon: Users,
  },
]

export function AdminSidebar() {
  const location = useLocation()

  return (
    <aside className="w-64 bg-surface border-r border-line flex flex-col shrink-0 min-h-screen">
      {/* Brand / Logo Header */}
      <div className="h-16 border-b border-line flex items-center px-6 gap-3">
        <div className="w-8 h-8 rounded-lg bg-brand flex items-center justify-center text-brand-foreground shadow-xs font-bold">
          <Shield className="w-4 h-4" />
        </div>
        <div>
          <div className="text-sm font-bold font-heading text-heading tracking-wide">LOS ADMIN</div>
          <div className="text-[11px] text-muted">Thẩm định tín dụng</div>
        </div>
      </div>

      {/* Nav List */}
      <nav className="flex-1 py-4 px-3 space-y-1">
        {NAV_ITEMS.map((item) => {
          const isActive = location.pathname.startsWith(item.path)
          const Icon = item.icon
          return (
            <Link
              key={item.path}
              to={item.path}
              className={`flex items-center gap-3.5 px-4 py-3 rounded-lg text-sm font-medium transition-all ${
                isActive
                  ? 'bg-brand/10 text-brand border border-brand/30 font-semibold shadow-2xs'
                  : 'text-body hover:text-heading hover:bg-page border border-transparent'
              }`}
            >
              <Icon className={`w-5 h-5 ${isActive ? 'text-brand' : 'text-muted'}`} />
              <span>{item.name}</span>
            </Link>
          )
        })}
      </nav>

      {/* Footer Info */}
      <div className="p-4 border-t border-line text-xs text-muted space-y-1">
        <div className="flex items-center gap-2">
          <span className="w-2 h-2 rounded-full bg-brand animate-pulse" />
          <span className="text-body font-medium">Hệ thống sẵn sàng</span>
        </div>
        <p className="text-[11px] text-muted">Gateway: Healthy • Mode: Mock</p>
      </div>
    </aside>
  )
}

