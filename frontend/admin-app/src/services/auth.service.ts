import type { LoginRequest, TokenResponse, UserOut } from '@shared/index'
import { apiClient } from '@/lib/api-client'

export const authService = {
  async login(payload: LoginRequest): Promise<TokenResponse> {
    const { data } = await apiClient.post<TokenResponse>('/auth/login', payload)
    return data
  },

  async getMe(): Promise<UserOut> {
    const { data } = await apiClient.get<UserOut>('/auth/me')
    return data
  },
}

