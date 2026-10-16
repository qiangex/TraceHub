import { request } from '../request';

/** 成员列表 */
export function fetchUsers() {
  return request<Api.User.User[]>({ url: '/users', method: 'get' });
}

/** 成员下拉选项 */
export function fetchUserOptions() {
  return request<Api.User.Brief[]>({ url: '/users/options', method: 'get' });
}

/** 新增成员 */
export function createUser(payload: Api.User.CreatePayload) {
  return request<Api.User.User>({ url: '/users', method: 'post', data: payload });
}

/** 更新成员 */
export function updateUser(id: number, payload: Api.User.UpdatePayload) {
  return request<Api.User.User>({ url: `/users/${id}`, method: 'patch', data: payload });
}
