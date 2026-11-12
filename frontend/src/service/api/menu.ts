import { request } from '../request';
import { toQueryParams } from '../request/shared';

/** 菜单树 */
export function fetchMenuTree(params: { keyword?: string; status?: string } = {}) {
  return request<Api.Menu.Node[]>({ url: '/system/menus/tree', method: 'get', params: toQueryParams(params) });
}

/** 可绑定静态路由 */
export function fetchMenuRoutes() {
  return request<Record<string, { path: string; component: string }>>({ url: '/system/menus/routes', method: 'get' });
}

/** 新增菜单 */
export function createMenu(payload: Api.Menu.CreatePayload) {
  return request<Api.Menu.Node>({ url: '/system/menus', method: 'post', data: payload });
}

/** 更新菜单 */
export function updateMenu(id: number, payload: Api.Menu.UpdatePayload) {
  return request<Api.Menu.Node>({ url: `/system/menus/${id}`, method: 'patch', data: payload });
}

/** 删除菜单 */
export function deleteMenu(id: number) {
  return request<void>({ url: `/system/menus/${id}`, method: 'delete' });
}

/** 级联删除菜单及其子菜单 */
export function cascadeDeleteMenus(payload: Api.Menu.CascadeDeletePayload) {
  return request<void>({
    url: '/system/menus/cascade-delete',
    method: 'post',
    data: payload
  });
}
