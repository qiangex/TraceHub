import { request } from '../request';
import { toQueryParams } from '../request/shared';

/** 用户列表 */
export function fetchUsers(params: { include_inactive?: boolean; keyword?: string; dept_id?: number } = {}) {
  return request<Api.User.Detail[]>({ url: '/system/users', method: 'get', params: toQueryParams(params) });
}

/** 用户下拉选项 */
export function fetchUserOptions(params: { include_inactive?: boolean } = {}) {
  return request<Api.User.Brief[]>({
    url: '/system/users/options',
    method: 'get',
    params: toQueryParams(params)
  });
}

/** 新增用户 */
export function createUser(payload: Api.User.CreatePayload) {
  return request<Api.User.Detail>({ url: '/system/users', method: 'post', data: payload });
}

/** 更新用户 */
export function updateUser(id: number, payload: Api.User.UpdatePayload) {
  return request<Api.User.Detail>({ url: `/system/users/${id}`, method: 'patch', data: payload });
}

/** 删除用户 */
export function deleteUser(id: number) {
  return request<void>({ url: `/system/users/${id}`, method: 'delete' });
}
