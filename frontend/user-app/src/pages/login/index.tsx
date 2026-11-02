import { Link } from 'react-router'

export default function LoginPage() {
  return (
    <div className="min-h-screen bg-slate-50 flex items-center justify-center p-4">
      <div className="w-full max-w-md bg-white border border-slate-200 rounded-xl p-6 space-y-4">
        <h1 className="text-xl font-bold text-slate-900">Đăng nhập Chuyên viên (Analyst)</h1>
        <p className="text-xs text-slate-500">
          File: <code>src/pages/login/index.tsx</code> • URL: <code>/login</code>
        </p>
        <Link
          to="/workspaces"
          className="block w-full text-center py-2.5 rounded-lg bg-blue-600 text-white text-sm font-medium hover:bg-blue-700"
        >
          Vào Workspace
        </Link>
      </div>
    </div>
  )
}

