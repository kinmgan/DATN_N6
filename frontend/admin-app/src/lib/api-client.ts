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

apiClient.interceptors.response.use(
  (response) => response,
  (error) => {
    const requestUrl = error.config?.url ?? ''
    if (
      axios.isAxiosError(error) &&
      error.response?.status === 401 &&
      !requestUrl.includes('/auth/login')
    ) {
      localStorage.removeItem(ADMIN_ACCESS_TOKEN_KEY)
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
