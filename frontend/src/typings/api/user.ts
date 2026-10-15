export type UserRole = 'admin' | 'member' | 'viewer'

/** 下拉选择用的精简成员结构。 */
export interface UserBrief {
  id: number
  username: string
  display_name: string
}

export interface User extends UserBrief {
  email?: string | null
  role: UserRole
  avatar_url?: string | null
  is_active: boolean
  created_at: string
}

export interface UserCreatePayload {
  username: string
  display_name: string
  password: string
  role: UserRole
  email?: string | null
}

export interface UserUpdatePayload {
  display_name?: string
  email?: string | null
  role?: UserRole
  password?: string
  is_active?: boolean
}
