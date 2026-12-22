import type { UserRole } from './enums'

export interface LoginRequest {
  username: string
  password: string
  expected_role?: UserRole
}

export interface MicrosoftSsoRequest {
  id_token: string
  expected_role?: UserRole
}

export interface UserOut {
  user_id: string
  username: string
  email: string
  role: UserRole
  is_active: boolean
  created_at: string
}

export interface TokenResponse {
  access_token: string
  token_type: string
  user: UserOut
}

