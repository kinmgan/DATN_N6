import axios from 'axios'

export const ADMIN_ACCESS_TOKEN_KEY = 'admin_access_token'

export const apiClient = axios.create({
  baseURL: '/api/v1',
  headers: {
    'Content-Type': 'application/json',
  },
})

apiClient.interceptors.request.use((config) => {
  const token = localStorage.getItem(ADMIN_ACCESS_TOKEN_KEY)
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

type UnauthorizedHandler = () => void
let onUnauthorized: UnauthorizedHandler | null = null

/** Store đăng ký hàm dọn phiên (tránh import vòng giữa api-client và auth.store). */
export function setUnauthorizedHandler(handler: UnauthorizedHandler) {
  onUnauthorized = handler
}

// Các URL trả 401 vì lý do nghiệp vụ (sai mật khẩu...) chứ không phải phiên hết hạn
const AUTH_FLOW_URLS = ['/auth/login', '/auth/sso', '/auth/change-password']

apiClient.interceptors.response.use(
  (response) => response,
  (error) => {
    const requestUrl = error.config?.url ?? ''
    if (
      axios.isAxiosError(error) &&
      error.response?.status === 401 &&
      !AUTH_FLOW_URLS.some((u) => requestUrl.includes(u))
    ) {
      localStorage.removeItem(ADMIN_ACCESS_TOKEN_KEY)
      // Phiên hết hạn/bị thu hồi/tài khoản bị khóa: xóa store để ProtectedRoute đẩy về /login
      onUnauthorized?.()
    }
    return Promise.reject(error)
  },
)

export function getErrorMessage(
  error: unknown,
  fallback = 'Đã xảy ra lỗi, vui lòng thử lại',
): string {
  if (axios.isAxiosError(error)) {
    const backendMessage = error.response?.data?.error?.message
    if (typeof backendMessage === 'string' && backendMessage.trim()) {
      return backendMessage
    }
  }
  return error instanceof Error ? error.message : fallback
}
