import { request } from '@/service/request'
import type { User, UserBrief, UserCreatePayload, UserUpdatePayload } from '@/typings/api'

export function fetchUsers() {
  return request<User[]>({ url: '/users', method: 'get' })
}

export function fetchUserOptions() {
  return request<UserBrief[]>({ url: '/users/options', method: 'get' })
}

export function createUser(payload: UserCreatePayload) {
  return request<User>({ url: '/users', method: 'post', data: payload })
}

export function updateUser(id: number, payload: UserUpdatePayload) {
  return request<User>({ url: `/users/${id}`, method: 'patch', data: payload })
}
