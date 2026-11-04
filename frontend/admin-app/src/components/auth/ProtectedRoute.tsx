import { useEffect } from 'react'
import { Navigate, Outlet, useLocation } from 'react-router'
import { useAuthStore } from '@/stores/auth.store'

export function ProtectedRoute() {
  const { user, isInitialized, hydrate } = useAuthStore()
  const location = useLocation()

  useEffect(() => {
    if (!isInitialized) {
      void hydrate()
    }
  }, [isInitialized, hydrate])

  if (!isInitialized) {
    return (
      <div className="min-h-screen bg-zinc-950 text-zinc-100 flex items-center justify-center">
        <div className="flex flex-col items-center gap-3">
          <div className="w-8 h-8 border-2 border-zinc-700 border-t-emerald-500 rounded-full animate-spin" />
          <p className="text-sm text-zinc-400">Đang kiểm tra quyền Quản trị viên...</p>
        </div>
      </div>
    )
  }

  if (!user || user.role !== 'ADMIN') {
    return <Navigate to="/login" replace state={{ from: location }} />
  }

  return <Outlet />
}

export function GuestRoute() {
  const { user, isInitialized, hydrate } = useAuthStore()

  useEffect(() => {
    if (!isInitialized) {
      void hydrate()
    }
  }, [isInitialized, hydrate])

  if (!isInitialized) {
    return (
      <div className="min-h-screen bg-zinc-950 text-zinc-100 flex items-center justify-center">
        <div className="w-8 h-8 border-2 border-zinc-700 border-t-emerald-500 rounded-full animate-spin" />
      </div>
    )
  }

  if (user && user.role === 'ADMIN') {
    return <Navigate to="/dashboard" replace />
  }

  return <Outlet />
}

