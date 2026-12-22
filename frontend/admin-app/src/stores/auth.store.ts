import type { LoginRequest, TokenResponse, UserOut } from '@shared/index'
import { create } from 'zustand'
import { ADMIN_ACCESS_TOKEN_KEY, setUnauthorizedHandler } from '@/lib/api-client'
import { authService } from '@/services/auth.service'

interface AuthState {
  user: UserOut | null
  token: string | null
  isInitialized: boolean
  isLoading: boolean
  login: (payload: LoginRequest) => Promise<void>
  loginWithMicrosoft: (idToken: string) => Promise<void>
  hydrate: () => Promise<void>
  logout: () => void
}

type SetState = (partial: Partial<AuthState>) => void

/** Dùng chung cho đăng nhập mật khẩu và SSO: kiểm tra vai trò rồi lưu phiên. */
async function runLogin(
  set: SetState,
  request: () => Promise<TokenResponse>,
  mismatchMessage: string,
) {
  set({ isLoading: true })
  try {
    const data = await request()
    if (data.user.role !== 'ADMIN') {
      authService.logout(data.access_token).catch(() => undefined)
      localStorage.removeItem(ADMIN_ACCESS_TOKEN_KEY)
      set({ user: null, token: null, isLoading: false })
      throw new Error(mismatchMessage)
    }
    localStorage.setItem(ADMIN_ACCESS_TOKEN_KEY, data.access_token)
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
}

export const useAuthStore = create<AuthState>((set) => ({
  user: null,
  token: localStorage.getItem(ADMIN_ACCESS_TOKEN_KEY),
  isInitialized: false,
  isLoading: false,

  async login(payload: LoginRequest) {
    await runLogin(set, () => authService.login(payload), 'Sai tên đăng nhập hoặc mật khẩu')
  },

  async loginWithMicrosoft(idToken: string) {
    await runLogin(
      set,
      () => authService.loginMicrosoft(idToken),
      'Tài khoản Microsoft này chưa được cấp quyền truy cập hệ thống, vui lòng liên hệ quản trị viên',
    )
  },

  async hydrate() {
    const token = localStorage.getItem(ADMIN_ACCESS_TOKEN_KEY)
    if (!token) {
      set({ user: null, token: null, isInitialized: true })
      return
    }

    try {
      const user = await authService.getMe()
      if (user.role !== 'ADMIN') {
        localStorage.removeItem(ADMIN_ACCESS_TOKEN_KEY)
        set({ user: null, token: null, isInitialized: true })
        return
      }
      set({ user, token, isInitialized: true })
    } catch {
      localStorage.removeItem(ADMIN_ACCESS_TOKEN_KEY)
      set({ user: null, token: null, isInitialized: true })
    }
  },

  logout() {
    // Fire-and-forget: thu hồi token phía server; lỗi bị bỏ qua vì token cục bộ vẫn bị xoá.
    const token = localStorage.getItem(ADMIN_ACCESS_TOKEN_KEY)
    if (token) authService.logout(token).catch(() => undefined)
    localStorage.removeItem(ADMIN_ACCESS_TOKEN_KEY)
    set({ user: null, token: null, isInitialized: true })
  },
}))

setUnauthorizedHandler(() => {
  useAuthStore.setState({ user: null, token: null, isInitialized: true })
})
