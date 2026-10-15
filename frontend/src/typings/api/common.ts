/** 后端分页容器。字段名与接口保持一致（pageSize 是驼峰）。 */
export interface PageResult<T> {
  items: T[]
  total: number
  page: number
  pageSize: number
}

/** 统计用的分组计数。 */
export interface CountBucket {
  key: string
  label: string
  count: number
}
