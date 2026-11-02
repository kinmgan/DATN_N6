import { Link } from 'react-router'

export default function AdminLoginPage() {
  return (
    <div className="min-h-screen bg-zinc-950 text-zinc-100 flex items-center justify-center p-4">
      <div className="w-full max-w-md bg-zinc-900 border border-zinc-800 rounded-xl p-6 space-y-4">
        <h1 className="text-xl font-bold">Đăng nhập Quản trị viên (Admin)</h1>
        <p className="text-xs text-zinc-400">
          File: <code>src/pages/login/index.tsx</code> • URL: <code>/login</code>
        </p>
        <Link
          to="/dashboard"
          className="block w-full text-center py-2.5 rounded-lg bg-emerald-600 text-white text-sm font-medium hover:bg-emerald-500"
        >
          Vào Dashboard
        </Link>
      </div>
    </div>
  )
}

