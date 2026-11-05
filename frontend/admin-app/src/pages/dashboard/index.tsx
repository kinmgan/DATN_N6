import type { SourceSystemStatus, UserRole } from '@shared/index'
import { Activity, Database, LogOut, FileText, ShieldAlert, User, Users } from 'lucide-react'
import { Link, useNavigate } from 'react-router'
import { useAuthStore } from '@/stores/auth.store'

const REQUIRED_ROLE: UserRole = 'ADMIN'
const SYSTEM_STATUS: SourceSystemStatus = 'HEALTHY'

export default function AdminDashboardPage() {
  const navigate = useNavigate()
  const { user, logout } = useAuthStore()

  function handleLogout() {
    logout()
    navigate('/login', { replace: true })
  }

  const pages = [
    {
      name: 'Quản lý Hồ sơ vay (LOS)',
      path: '/applications',
      file: 'src/pages/applications/index.tsx',
      icon: FileText,
      desc: 'Theo dõi danh sách hồ sơ vay, phân công chuyên viên và đóng/mở workspace',
    },
    {
      name: 'Quản lý Định danh & Phân quyền',
      path: '/users',
      file: 'src/pages/users/index.tsx',
      icon: Users,
      desc: 'Quản lý tài khoản Admin/Analyst, kích hoạt và thu hồi quyền truy cập',
    },
    {
      name: 'Vận hành Kho tri thức (DMS/LOS Sync)',
      path: '/knowledge',
      file: 'src/pages/knowledge/index.tsx',
      icon: Database,
      desc: 'Giám sát tiến trình đồng bộ tài liệu, bóc tách văn bản và lập chỉ mục Vector',
    },
    {
      name: 'Nhật ký Kiểm toán & Truy vết (Audit)',
      path: '/audit',
      file: 'src/pages/audit/index.tsx',
      icon: Activity,
      desc: 'Theo dõi lịch sử truy vấn AI, đánh giá chất lượng câu trả lời và trạng thái nguồn ngoài',
    },
  ]

  return (
    <div className="min-h-screen bg-zinc-950 text-zinc-100 p-8">
      <div className="max-w-6xl mx-auto space-y-6">
        <header className="bg-zinc-900 border border-zinc-800 rounded-xl p-6 flex items-center justify-between">
          <div>
            <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-semibold bg-emerald-950 text-emerald-400 border border-emerald-800">
              <ShieldAlert className="w-3.5 h-3.5" />
              PORTAL: {REQUIRED_ROLE} • GATEWAY: {SYSTEM_STATUS}
            </span>
            <h1 className="text-2xl font-bold mt-2">
              Trung tâm Quản trị & Giám sát Hệ thống (Admin Portal)
            </h1>
            <p className="text-sm text-zinc-400 mt-1">
              File: <code>src/pages/dashboard/index.tsx</code> • URL: <code>/dashboard</code>
            </p>
          </div>
          <div className="flex items-center gap-3">
            {user && (
              <div className="flex items-center gap-2 px-3 py-1.5 rounded-lg bg-zinc-800 text-zinc-200 text-xs font-medium border border-zinc-700">
                <User className="w-3.5 h-3.5 text-emerald-400" />
                <span>{user.username}</span>
                <span className="text-zinc-500">•</span>
                <span className="text-zinc-400">{user.email}</span>
              </div>
            )}
            <button
              type="button"
              onClick={handleLogout}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg text-sm font-medium border border-zinc-700 hover:bg-zinc-800 transition-colors cursor-pointer"
            >
              <LogOut className="w-4 h-4" />
              <span>Đăng xuất</span>
            </button>
          </div>
        </header>

        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
          {pages.map((p) => {
            const Icon = p.icon
            return (
              <Link
                key={p.path}
                to={p.path}
                className="bg-zinc-900 border border-zinc-800 rounded-xl p-5 hover:border-blue-500 transition-colors block group"
              >
                <div className="p-2.5 w-fit rounded-lg bg-zinc-800 text-blue-400 group-hover:bg-blue-600 group-hover:text-white transition">
                  <Icon className="w-5 h-5" />
                </div>
                <h2 className="font-semibold text-zinc-100 mt-3">{p.name}</h2>
                <code className="text-xs text-blue-400">{p.file}</code>
                <p className="text-sm text-zinc-400 mt-2">{p.desc}</p>
              </Link>
            )
          })}
        </div>
      </div>
    </div>
  )
}
