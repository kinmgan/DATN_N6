import type { LoginRequest, TokenResponse, UserOut } from '@shared/index'
import { apiClient } from '@/lib/api-client'

export const authService = {
  async login(payload: LoginRequest): Promise<TokenResponse> {
    const { data } = await apiClient.post<TokenResponse>('/auth/login', {
      ...payload,
      expected_role: 'ANALYST',
    })
    return data
  },

  /** SSO Microsoft: đổi id_token (backend tự kiểm tra) lấy JWT nội bộ. */
  async loginMicrosoft(idToken: string): Promise<TokenResponse> {
    const { data } = await apiClient.post<TokenResponse>('/auth/sso/microsoft', {
      id_token: idToken,
      expected_role: 'ANALYST',
    })
    return data
  },

  /** Thu hồi token phía server (SEC-03). Lỗi mạng/401 bị bỏ qua: client vẫn xoá token cục bộ. */
  async logout(token: string): Promise<void> {
    // Header tường minh: interceptor chạy bất đồng bộ nên có thể đọc token sau khi đã bị xoá khỏi localStorage.
    await apiClient.post('/auth/logout', null, { headers: { Authorization: `Bearer ${token}` } })
  },

  async getMe(): Promise<UserOut> {
    const { data } = await apiClient.get<UserOut>('/auth/me')
    return data
  },
}

