import { request } from '@/service/request'
import type { LoginPayload, LoginResult, User } from '@/typings/api'

export function fetchLogin(payload: LoginPayload) {
  return request<LoginResult>({ url: '/auth/login', method: 'post', data: payload })
}

export function fetchUserInfo() {
  return request<User>({ url: '/auth/me', method: 'get' })
}
