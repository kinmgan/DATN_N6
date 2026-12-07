import type { LoginRequest, UserOut } from '@shared/index'
import { create } from 'zustand'
import { ACCESS_TOKEN_KEY } from '@/lib/api-client'
import { authService } from '@/services/auth.service'

interface AuthState {
  user: UserOut | null
  token: string | null
  isInitialized: boolean
  isLoading: boolean
  login: (payload: LoginRequest) => Promise<void>
  hydrate: () => Promise<void>
  logout: () => void
}

export const useAuthStore = create<AuthState>((set) => ({
  user: null,
  token: localStorage.getItem(ACCESS_TOKEN_KEY),
  isInitialized: false,
  isLoading: false,

  async login(payload: LoginRequest) {
    set({ isLoading: true })
    try {
      const data = await authService.login(payload)
      if (data.user.role !== 'ANALYST') {
        localStorage.removeItem(ACCESS_TOKEN_KEY)
        set({ user: null, token: null, isLoading: false })
        throw new Error('Tài khoản Quản trị viên vui lòng đăng nhập tại cổng Admin Portal')
      }
      localStorage.setItem(ACCESS_TOKEN_KEY, data.access_token)
      set({
        user: data.user,
        token: data.access_token,
        isInitialized: true,
        isLoading: false,
      })
    } catch (error) {
      set({ isLoading: false })
      throw error
    }
  },

  async hydrate() {
    const token = localStorage.getItem(ACCESS_TOKEN_KEY)
    if (!token) {
      set({ user: null, token: null, isInitialized: true })
      return
    }

    try {
      const user = await authService.getMe()
      if (user.role !== 'ANALYST') {
        localStorage.removeItem(ACCESS_TOKEN_KEY)
        set({ user: null, token: null, isInitialized: true })
        return
      }
      set({ user, token, isInitialized: true })
    } catch {
      localStorage.removeItem(ACCESS_TOKEN_KEY)
      set({ user: null, token: null, isInitialized: true })
    }
  },

  logout() {
    // Fire-and-forget: thu hồi token phía server; lỗi bị bỏ qua vì token cục bộ vẫn bị xoá.
    const token = localStorage.getItem(ACCESS_TOKEN_KEY)
    if (token) authService.logout(token).catch(() => undefined)
    localStorage.removeItem(ACCESS_TOKEN_KEY)
    set({ user: null, token: null, isInitialized: true })
  },
}))

