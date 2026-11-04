/**
 * Service layer cho User Management API
 * Ánh xạ 1-1 với backend: app/modules/identity/controllers/users_controller.py
 */

import type { UserRole } from '@shared/index'
import { apiClient } from '@/lib/api-client'

// ─── Types (mirror backend DTOs) ─────────────────────────────────────────────

export interface UsersOut {
  user_id: string
  username: string
  email: string
  role: UserRole
  is_active: boolean
  created_at: string
}

export interface UserListResponse {
  items: UsersOut[]
  total: number
  offset: number
  limit: number
}

export interface UserCreateRequest {
  username: string
  email: string
  password: string
  role: UserRole
}

export interface UserUpdateRequest {
  email?: string
  role?: UserRole
  is_active?: boolean
}

export interface UserResetPasswordRequest {
  new_password: string
}

export interface ListUsersParams {
  role?: UserRole | ''
  is_active?: boolean | ''
  search?: string
  offset?: number
  limit?: number
}

// ─── API calls ────────────────────────────────────────────────────────────────

export const usersService = {
  list: async (params: ListUsersParams = {}): Promise<UserListResponse> => {
    const p: Record<string, string | number | boolean> = {}
    if (params.role) p.role = params.role
    if (params.is_active !== '' && params.is_active !== undefined) p.is_active = params.is_active
    if (params.search) p.search = params.search
    if (params.offset !== undefined) p.offset = params.offset
    if (params.limit !== undefined) p.limit = params.limit
    const { data } = await apiClient.get<UserListResponse>('/admin/users', { params: p })
    return data
  },

  get: async (userId: string): Promise<UsersOut> => {
    const { data } = await apiClient.get<UsersOut>(`/admin/users/${userId}`)
    return data
  },

  create: async (body: UserCreateRequest): Promise<UsersOut> => {
    const { data } = await apiClient.post<UsersOut>('/admin/users', body)
    return data
  },

  update: async (userId: string, body: UserUpdateRequest): Promise<UsersOut> => {
    const { data } = await apiClient.patch<UsersOut>(`/admin/users/${userId}`, body)
    return data
  },

  resetPassword: async (userId: string, body: UserResetPasswordRequest): Promise<UsersOut> => {
    const { data } = await apiClient.post<UsersOut>(`/admin/users/${userId}/reset-password`, body)
    return data
  },

  delete: async (userId: string): Promise<void> => {
    await apiClient.delete(`/admin/users/${userId}`)
  },
}

