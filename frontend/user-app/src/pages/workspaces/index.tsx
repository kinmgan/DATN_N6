import type { UserRole, WorkspaceStatus } from '@shared/index'
import { Briefcase, FileSearch, MessageSquareText, ShieldCheck } from 'lucide-react'
import { Link } from 'react-router'

const REQUIRED_ROLE: UserRole = 'ANALYST'
const DEFAULT_STATUS: WorkspaceStatus = 'READY'

export default function WorkspacesIndexPage() {
  const modules = [
    {
      name: 'Workspace & Hồ sơ',
      folder: 'src/pages/workspaces/',
      icon: Briefcase,
      desc: 'Quản lý không gian làm việc và phân công thẩm định',
    },
    {
      name: 'Trợ lý AI & Hội thoại',
      folder: 'src/pages/workspaces/[workspaceId].tsx',
      icon: MessageSquareText,
      desc: 'Tương tác Hỏi - Đáp trực tiếp với Agent trên hồ sơ vay',
    },
    {
      name: 'Thẩm định Tín dụng (LOS)',
      folder: 'src/services/credit.service.ts',
      icon: ShieldCheck,
      desc: 'Phân tích chỉ số tài chính, dòng tiền và báo cáo tín dụng',
    },
    {
      name: 'Tra cứu & Xác minh (DMS)',
      folder: 'src/services/knowledge.service.ts',
      icon: FileSearch,
      desc: 'Đối chiếu chứng từ kho tri thức và truy vấn nguồn ngoài',
    },
  ]

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900 p-8">
      <div className="max-w-5xl mx-auto space-y-6">
        <header className="bg-white border border-slate-200 rounded-xl p-6 shadow-xs flex items-center justify-between">
          <div>
            <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-semibold bg-blue-50 text-blue-700 border border-blue-200">
              PORTAL: {REQUIRED_ROLE} • STATUS: {DEFAULT_STATUS}
            </span>
            <h1 className="text-2xl font-bold mt-2">
              Danh sách Không gian Thẩm định (User Portal)
            </h1>
            <p className="text-sm text-slate-500 mt-1">
              File: <code>src/pages/workspaces/index.tsx</code> • URL: <code>/workspaces</code>
            </p>
          </div>
          <div className="flex gap-2">
            <Link
              to="/workspaces/demo-001"
              className="px-3.5 py-2 rounded-lg text-sm font-medium bg-blue-600 text-white hover:bg-blue-700 transition-colors"
            >
              Mở Hồ sơ mẫu #demo-001
            </Link>
            <Link
              to="/login"
              className="px-3.5 py-2 rounded-lg text-sm font-medium border border-slate-200 hover:bg-slate-100 transition-colors"
            >
              Trang Login
            </Link>
          </div>
        </header>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {modules.map((mod) => {
            const Icon = mod.icon
            return (
              <div
                key={mod.name}
                className="bg-white border border-slate-200 rounded-xl p-5 hover:border-blue-400 transition-colors"
              >
                <div className="flex items-center gap-3">
                  <div className="p-2.5 rounded-lg bg-blue-50 text-blue-600">
                    <Icon className="w-5 h-5" />
                  </div>
                  <div>
                    <h2 className="font-semibold text-slate-800">{mod.name}</h2>
                    <code className="text-xs text-slate-500">{mod.folder}</code>
                  </div>
                </div>
                <p className="text-sm text-slate-600 mt-3">{mod.desc}</p>
              </div>
            )
          })}
        </div>
      </div>
    </div>
  )
}
