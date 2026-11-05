import type { ReactNode } from 'react'
import { AdminSidebar } from './AdminSidebar'

export function AdminLayout({ children }: { children: ReactNode }) {
  return (
    <div className="min-h-screen bg-page text-body flex flex-row">
      <AdminSidebar />
      <main className="flex-1 overflow-x-hidden min-h-screen bg-page p-6 md:p-8">
        {children}
      </main>
    </div>
  )
}

