import { request } from '../request';
import { toQueryParams } from '../request/shared';

/** 角色列表 */
export function fetchRoles(params: { keyword?: string; status?: string } = {}) {
  return request<Api.Role.ListItem[]>({ url: '/system/roles', method: 'get', params: toQueryParams(params) });
}

/** 角色选项 */
export function fetchRoleOptions() {
  return request<Api.Role.Brief[]>({ url: '/system/roles/options', method: 'get' });
}

/** 角色权限分配菜单树 */
export function fetchRoleMenuOptions() {
  return request<Api.Menu.Node[]>({ url: '/system/roles/menu-options', method: 'get' });
}

/** 角色详情 */
export function fetchRoleDetail(id: number) {
  return request<Api.Role.Detail>({ url: `/system/roles/${id}`, method: 'get' });
}

/** 新增角色 */
export function createRole(payload: Api.Role.CreatePayload) {
  return request<Api.Role.Detail>({ url: '/system/roles', method: 'post', data: payload });
}

/** 更新角色 */
export function updateRole(id: number, payload: Api.Role.UpdatePayload) {
  return request<Api.Role.Detail>({ url: `/system/roles/${id}`, method: 'patch', data: payload });
}

/** 角色已分配用户 */
export function fetchRoleUsers(id: number) {
  return request<Api.User.Detail[]>({ url: `/system/roles/${id}/users`, method: 'get' });
}

/** 角色候选用户 */
export function fetchRoleUserOptions(id: number) {
  return request<Api.User.Detail[]>({ url: `/system/roles/${id}/user-options`, method: 'get' });
}

/** 同步角色用户 */
export function updateRoleUsers(id: number, payload: Api.Role.UsersUpdatePayload) {
  return request<Api.User.Detail[]>({ url: `/system/roles/${id}/users`, method: 'put', data: payload });
}

/** 分配角色权限 */
export function assignRolePermissions(id: number, payload: Api.Role.PermissionUpdatePayload) {
  return request<Api.Role.Detail>({ url: `/system/roles/${id}/permissions`, method: 'put', data: payload });
}

/** 删除角色 */
export function deleteRole(id: number) {
  return request<void>({ url: `/system/roles/${id}`, method: 'delete' });
}
