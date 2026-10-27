import { request } from "../request";
import { toQueryParams } from "../request/shared";

/** 代码仓库列表 */
export function fetchCodeRepositories() {
  return request<Api.CodeRepository.Repository[]>({ url: "/code/repositories", method: "get" });
}

/** 新建代码仓库 */
export function createCodeRepository(
  payload: Api.CodeRepository.RepositoryPayload & { name: string },
) {
  return request<Api.CodeRepository.Repository>({
    url: "/code/repositories",
    method: "post",
    data: payload,
  });
}

/** 更新代码仓库 */
export function updateCodeRepository(id: number, payload: Api.CodeRepository.RepositoryPayload) {
  return request<Api.CodeRepository.Repository>({
    url: `/code/repositories/${id}`,
    method: "patch",
    data: payload,
  });
}

/** 删除代码仓库 */
export function deleteCodeRepository(id: number) {
  return request<void>({ url: `/code/repositories/${id}`, method: "delete" });
}

/** 启动异步拉取任务 */
export function startRepositorySync(id: number) {
  return request<Api.CodeRepository.SyncState>({
    url: `/code/repositories/${id}/sync`,
    method: "post",
    timeout: 30000,
  });
}

/** 查询 SVN 拉取任务进度 */
export function fetchRepositorySyncState(id: number) {
  return request<Api.CodeRepository.SyncState>({
    url: `/code/repositories/${id}/sync`,
    method: "get",
  });
}

/** SVN 提交记录 */
export function fetchCodeCommits(filters: Api.CodeRepository.CommitFilters = {}) {
  return request<Api.Common.PageResult<Api.CodeRepository.Commit>>({
    url: "/code/commits",
    method: "get",
    params: toQueryParams(filters),
  });
}

/** 提交详情与按需读取的代码差异 */
export function fetchCodeCommitDetail(commitId: number) {
  return request<Api.CodeRepository.CommitDetail>({
    url: `/code/commits/${commitId}`,
    method: "get",
  });
}
