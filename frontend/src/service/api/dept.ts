import { request } from '../request';
import { toQueryParams } from '../request/shared';

/** 部门树 */
export function fetchDeptTree(params: { keyword?: string; status?: string } = {}) {
  return request<Api.Dept.Node[]>({
    url: '/system/depts/tree',
    method: 'get',
    params: toQueryParams(params)
  });
}

/** 部门树选项 */
export function fetchDeptOptions() {
  return request<Api.Dept.Brief[]>({ url: '/system/depts/options', method: 'get' });
}

/** 业务表单可选部门树（按当前数据权限裁剪） */
export function fetchBusinessDeptOptions() {
  return request<Api.Dept.Brief[]>({ url: '/system/depts/business-options', method: 'get' });
}

/** 新增部门 */
export function createDept(payload: Api.Dept.CreatePayload) {
  return request<Api.Dept.Node>({ url: '/system/depts', method: 'post', data: payload });
}

/** 更新部门 */
export function updateDept(id: number, payload: Api.Dept.UpdatePayload) {
  return request<Api.Dept.Node>({ url: `/system/depts/${id}`, method: 'patch', data: payload });
}

/** 删除部门 */
export function deleteDept(id: number) {
  return request<void>({ url: `/system/depts/${id}`, method: 'delete' });
}
