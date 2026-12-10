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
      <div className="min-h-screen bg-surface-elevated flex items-center justify-center">
        <div className="flex flex-col items-center gap-3">
          <div className="w-8 h-8 border-2 border-slate-300 border-t-slate-800 rounded-full animate-spin" />
          <p className="text-sm text-slate-500">Đang kiểm tra phiên đăng nhập...</p>
        </div>
      </div>
    )
  }

  if (!user || user.role !== 'ANALYST') {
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
      <div className="min-h-screen bg-surface-elevated flex items-center justify-center">
        <div className="w-8 h-8 border-2 border-slate-300 border-t-slate-800 rounded-full animate-spin" />
      </div>
    )
  }

  if (user && user.role === 'ANALYST') {
    return <Navigate to="/workspaces" replace />
  }

  return <Outlet />
}

