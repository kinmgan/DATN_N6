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
    <aside className="w-64 bg-zinc-900 border-r border-zinc-800 flex flex-col shrink-0 min-h-screen">
      {/* Brand / Logo Header */}
      <div className="h-16 border-b border-zinc-800 flex items-center px-6 gap-3">
        <div className="w-8 h-8 rounded-lg bg-blue-600 flex items-center justify-center text-white shadow-md shadow-blue-500/20 font-bold">
          <Shield className="w-4 h-4" />
        </div>
        <div>
          <div className="text-sm font-bold text-zinc-100 tracking-wide">LOS ADMIN</div>
          <div className="text-[11px] text-zinc-400">Thẩm định tín dụng</div>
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
                  ? 'bg-blue-600/20 text-blue-400 border border-blue-500/30 font-semibold shadow-sm'
                  : 'text-zinc-400 hover:text-zinc-100 hover:bg-zinc-800/60 border border-transparent'
              }`}
            >
              <Icon className={`w-5 h-5 ${isActive ? 'text-blue-400' : 'text-zinc-400'}`} />
              <span>{item.name}</span>
            </Link>
          )
        })}
      </nav>

      {/* Footer Info */}
      <div className="p-4 border-t border-zinc-800/80 text-xs text-zinc-500 space-y-1">
        <div className="flex items-center gap-2">
          <span className="w-2 h-2 rounded-full bg-emerald-500 animate-pulse" />
          <span className="text-zinc-400 font-medium">Hệ thống sẵn sàng</span>
        </div>
        <p className="text-[11px] text-zinc-500">Gateway: Healthy • Mode: Mock</p>
      </div>
    </aside>
  )
}

