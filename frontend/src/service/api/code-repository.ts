import { request } from "../request";
import { toQueryParams } from "../request/shared";

/** 代码仓库列表 */
export function fetchCodeRepositories() {
  return request<Api.CodeRepository.Repository[]>({ url: "/code/repositories", method: "get" });
}

/** 新建代码仓库 */
export function createCodeRepository(
  payload: Api.CodeRepository.RepositoryPayload & { name: string; repository_key: string },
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

/** SVN 提交记录 */
export function fetchCodeCommits(filters: Api.CodeRepository.CommitFilters = {}) {
  return request<Api.Common.PageResult<Api.CodeRepository.Commit>>({
    url: "/code/commits",
    method: "get",
    params: toQueryParams(filters),
  });
}
