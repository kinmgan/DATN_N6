import { ArrowLeft } from 'lucide-react'
import { Link } from 'react-router'

export default function KnowledgeOpsPage() {
  return (
    <div className="min-h-screen bg-zinc-950 text-zinc-100 p-8">
      <div className="max-w-5xl mx-auto space-y-6">
        <Link
          to="/dashboard"
          className="inline-flex items-center gap-1.5 text-sm font-medium text-emerald-400 hover:underline"
        >
          <ArrowLeft className="w-4 h-4" /> Về Dashboard
        </Link>
        <div className="bg-zinc-900 border border-zinc-800 rounded-xl p-6">
          <h1 className="text-2xl font-bold">Vận hành Kho tri thức (DMS/LOS Sync)</h1>
          <p className="text-sm text-zinc-400 mt-1">
            File: <code>src/pages/knowledge/index.tsx</code> • URL: <code>/knowledge</code>
          </p>
        </div>
      </div>
    </div>
  )
}

