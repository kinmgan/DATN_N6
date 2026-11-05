import { ArrowLeft } from 'lucide-react'
import { Link } from 'react-router'

export default function AuditLogsPage() {
  return (
    <div className="min-h-screen bg-page text-body p-8">
      <div className="max-w-5xl mx-auto space-y-6">
        <Link
          to="/dashboard"
          className="inline-flex items-center gap-1.5 text-sm font-medium text-brand hover:underline"
        >
          <ArrowLeft className="w-4 h-4" /> Về Dashboard
        </Link>
        <div className="bg-surface border border-line rounded-xl p-6">
          <h1 className="text-2xl font-bold font-heading text-heading">
            Nhật ký Kiểm toán & Truy vết (Audit)
          </h1>
          <p className="text-sm text-muted mt-1">
            File: <code>src/pages/audit/index.tsx</code> • URL: <code>/audit</code>
          </p>
        </div>
      </div>
    </div>
  )
}

