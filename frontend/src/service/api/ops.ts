import { parseFilename, toQueryParams } from '../request/shared';
import { request } from '../request';

/** 被运维单位列表 */
export function fetchOpsUnits(filters: Api.Ops.UnitFilters = {}) {
  return request<Api.Common.PageResult<Api.Ops.UnitBrief>>({
    url: '/ops/units',
    method: 'get',
    params: toQueryParams(filters)
  });
}

/** 新增被运维单位 */
export function createOpsUnit(payload: Api.Ops.UnitCreatePayload) {
  return request<Api.Ops.UnitDetail>({ url: '/ops/units', method: 'post', data: payload });
}

/** 被运维单位详情 */
export function fetchOpsUnitDetail(id: number, includeDeleted = false) {
  return request<Api.Ops.UnitDetail>({
    url: `/ops/units/${id}`,
    method: 'get',
    params: toQueryParams({ include_deleted: includeDeleted || undefined })
  });
}

/** 更新被运维单位 */
export function updateOpsUnit(id: number, payload: Api.Ops.UnitUpdatePayload) {
  return request<Api.Ops.UnitDetail>({ url: `/ops/units/${id}`, method: 'patch', data: payload });
}

/** 单位移入回收站 */
export function deleteOpsUnit(id: number) {
  return request<void>({ url: `/ops/units/${id}`, method: 'delete' });
}

/** 从回收站恢复单位 */
export function restoreOpsUnit(id: number) {
  return request<Api.Ops.UnitDetail>({ url: `/ops/units/${id}/restore`, method: 'post' });
}

/** 批量或清空回收站彻底删除 */
export function purgeOpsUnits(payload: Api.Ops.PurgePayload) {
  return request<Api.Ops.PurgeResult>({ url: '/ops/units/purge', method: 'post', data: payload });
}

/** 创建人锁定单位 */
export function lockOpsUnit(id: number, payload: Api.Ops.LockPayload = {}) {
  return request<Api.Ops.UnitDetail>({ url: `/ops/units/${id}/lock`, method: 'post', data: payload });
}

/** 创建人或管理员解锁单位 */
export function unlockOpsUnit(id: number, payload: Api.Ops.LockPayload = {}) {
  return request<Api.Ops.UnitDetail>({ url: `/ops/units/${id}/unlock`, method: 'post', data: payload });
}

/** 单位下的服务器 */
export function fetchOpsServers(unitId: number, includeDeleted = false) {
  return request<Api.Ops.Server[]>({
    url: `/ops/units/${unitId}/servers`,
    method: 'get',
    params: toQueryParams({ include_deleted: includeDeleted || undefined })
  });
}

/** 新增服务器 */
export function createOpsServer(unitId: number, payload: Api.Ops.ServerCreatePayload) {
  return request<Api.Ops.Server>({
    url: `/ops/units/${unitId}/servers`,
    method: 'post',
    data: payload
  });
}

/** 更新服务器 */
export function updateOpsServer(id: number, payload: Api.Ops.ServerUpdatePayload) {
  return request<Api.Ops.Server>({ url: `/ops/servers/${id}`, method: 'patch', data: payload });
}

/** 删除服务器 */
export function deleteOpsServer(id: number) {
  return request<void>({ url: `/ops/servers/${id}`, method: 'delete' });
}

/** 恢复服务器 */
export function restoreOpsServer(id: number) {
  return request<Api.Ops.Server>({ url: `/ops/servers/${id}/restore`, method: 'post' });
}

/** 查看服务器密码明文 */
export function revealOpsServerSecret(id: number) {
  return request<Api.Ops.Secret>({ url: `/ops/servers/${id}/secret/reveal`, method: 'post' });
}

/** 单位下全部程序部署 */
export function fetchOpsDeployments(unitId: number, includeDeleted = false) {
  return request<Api.Ops.Deployment[]>({
    url: `/ops/units/${unitId}/deployments`,
    method: 'get',
    params: toQueryParams({ include_deleted: includeDeleted || undefined })
  });
}

/** 指定服务器上的程序部署 */
export function fetchOpsServerDeployments(serverId: number, includeDeleted = false) {
  return request<Api.Ops.Deployment[]>({
    url: `/ops/servers/${serverId}/deployments`,
    method: 'get',
    params: toQueryParams({ include_deleted: includeDeleted || undefined })
  });
}

/** 新增程序部署 */
export function createOpsDeployment(serverId: number, payload: Api.Ops.DeploymentCreatePayload) {
  return request<Api.Ops.Deployment>({
    url: `/ops/servers/${serverId}/deployments`,
    method: 'post',
    data: payload
  });
}

/** 更新程序部署 */
export function updateOpsDeployment(id: number, payload: Api.Ops.DeploymentUpdatePayload) {
  return request<Api.Ops.Deployment>({
    url: `/ops/deployments/${id}`,
    method: 'patch',
    data: payload
  });
}

/** 删除程序部署 */
export function deleteOpsDeployment(id: number) {
  return request<void>({ url: `/ops/deployments/${id}`, method: 'delete' });
}

/** 恢复程序部署 */
export function restoreOpsDeployment(id: number) {
  return request<Api.Ops.Deployment>({
    url: `/ops/deployments/${id}/restore`,
    method: 'post'
  });
}

/** 单位下的数据库 */
export function fetchOpsDatabases(unitId: number, includeDeleted = false) {
  return request<Api.Ops.Database[]>({
    url: `/ops/units/${unitId}/databases`,
    method: 'get',
    params: toQueryParams({ include_deleted: includeDeleted || undefined })
  });
}

/** 新增数据库 */
export function createOpsDatabase(unitId: number, payload: Api.Ops.DatabaseCreatePayload) {
  return request<Api.Ops.Database>({
    url: `/ops/units/${unitId}/databases`,
    method: 'post',
    data: payload
  });
}

/** 更新数据库 */
export function updateOpsDatabase(id: number, payload: Api.Ops.DatabaseUpdatePayload) {
  return request<Api.Ops.Database>({
    url: `/ops/databases/${id}`,
    method: 'patch',
    data: payload
  });
}

/** 删除数据库 */
export function deleteOpsDatabase(id: number) {
  return request<void>({ url: `/ops/databases/${id}`, method: 'delete' });
}

/** 恢复数据库 */
export function restoreOpsDatabase(id: number) {
  return request<Api.Ops.Database>({ url: `/ops/databases/${id}/restore`, method: 'post' });
}

/** 查看数据库密码明文 */
export function revealOpsDatabaseSecret(id: number) {
  return request<Api.Ops.Secret>({ url: `/ops/databases/${id}/secret/reveal`, method: 'post' });
}

/** 单位附件 */
export function fetchOpsAttachments(unitId: number, includeDeleted = false) {
  return request<Api.Ops.Attachment[]>({
    url: `/ops/units/${unitId}/attachments`,
    method: 'get',
    params: toQueryParams({ include_deleted: includeDeleted || undefined })
  });
}

/** 批量上传单位附件 */
export function uploadOpsAttachments(unitId: number, files: File[]) {
  const form = new FormData();
  files.forEach(file => form.append('files', file));

  return request<Api.Ops.Attachment[]>({
    url: `/ops/units/${unitId}/attachments`,
    method: 'post',
    data: form,
    timeout: 120000,
    headers: { 'Content-Type': 'multipart/form-data' }
  });
}

/** 读取已鉴权的附件预览 */
export function fetchOpsAttachmentPreview(id: number) {
  return request<Blob, 'blob'>({
    url: `/ops/attachments/${id}/preview`,
    method: 'get',
    responseType: 'blob'
  });
}

/** 下载附件 */
export async function downloadOpsAttachment(id: number) {
  const { data, error, response } = await request<Blob, 'blob'>({
    url: `/ops/attachments/${id}/download`,
    method: 'get',
    responseType: 'blob'
  });
  if (error) return { blob: null, filename: null };

  return {
    blob: data,
    filename: parseFilename(response?.headers?.['content-disposition']) ?? 'attachment'
  };
}

/** 删除附件 */
export function deleteOpsAttachment(id: number) {
  return request<void>({ url: `/ops/attachments/${id}`, method: 'delete' });
}

/** 恢复附件 */
export function restoreOpsAttachment(id: number) {
  return request<Api.Ops.Attachment>({
    url: `/ops/attachments/${id}/restore`,
    method: 'post'
  });
}

/** 单位变更记录 */
export function fetchOpsChanges(unitId: number, filters: Api.Ops.ChangeFilters = {}) {
  return request<Api.Ops.ChangeLog[]>({
    url: `/ops/units/${unitId}/changes`,
    method: 'get',
    params: toQueryParams(filters)
  });
}

/** 提交锁定单位删除申请 */
export function createOpsDeleteRequest(unitId: number, payload: Api.Ops.DeleteRequestCreatePayload) {
  return request<Api.Ops.DeleteRequest>({
    url: `/ops/units/${unitId}/delete-requests`,
    method: 'post',
    data: payload
  });
}

/** 删除申请列表 */
export function fetchOpsDeleteRequests(params: {
  status?: Api.Ops.DeleteRequestStatus;
  unit_id?: number;
  page?: number;
  pageSize?: number;
} = {}) {
  return request<Api.Common.PageResult<Api.Ops.DeleteRequest>>({
    url: '/ops/delete-requests',
    method: 'get',
    params: toQueryParams(params)
  });
}

/** 我提交的删除申请结果通知 */
export function fetchOpsDeleteRequestNotices(page = 1, pageSize = 10) {
  return request<Api.Common.PageResult<Api.Ops.DeleteRequest>>({
    url: '/ops/delete-requests/notices',
    method: 'get',
    params: toQueryParams({ page, pageSize })
  });
}

/** 标记删除申请结果已读 */
export function readOpsDeleteRequestNotice(id: number) {
  return request<Api.Ops.DeleteRequest>({
    url: `/ops/delete-requests/${id}/read`,
    method: 'post'
  });
}

/** 审批通过删除申请 */
export function approveOpsDeleteRequest(id: number, payload: Api.Ops.DeleteRequestActionPayload = {}) {
  return request<Api.Ops.DeleteRequest>({
    url: `/ops/delete-requests/${id}/approve`,
    method: 'post',
    data: payload
  });
}

/** 驳回删除申请 */
export function rejectOpsDeleteRequest(id: number, payload: Api.Ops.DeleteRequestActionPayload = {}) {
  return request<Api.Ops.DeleteRequest>({
    url: `/ops/delete-requests/${id}/reject`,
    method: 'post',
    data: payload
  });
}

/** 撤回删除申请 */
export function cancelOpsDeleteRequest(id: number, payload: Api.Ops.DeleteRequestActionPayload = {}) {
  return request<Api.Ops.DeleteRequest>({
    url: `/ops/delete-requests/${id}/cancel`,
    method: 'post',
    data: payload
  });
}

/** 彻底删除凭证 */
export function fetchOpsPurgeRecords(page = 1, pageSize = 20) {
  return request<Api.Common.PageResult<Api.Ops.PurgeRecord>>({
    url: '/ops/purge-records',
    method: 'get',
    params: toQueryParams({ page, pageSize })
  });
}
