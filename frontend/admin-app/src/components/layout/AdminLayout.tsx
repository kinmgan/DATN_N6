import type { ReactNode } from 'react'
import { AdminSidebar } from './AdminSidebar'

export function AdminLayout({ children }: { children: ReactNode }) {
  return (
    <div className="min-h-screen bg-page text-body flex flex-row">
      <AdminSidebar />
      <main className="flex-1 overflow-x-hidden min-h-screen p-6 md:p-8 bg-[radial-gradient(640px_360px_at_96%_0%,rgba(142,189,157,0.20),transparent_72%)]">
        {children}
      </main>
    </div>
  )
}

