import type { Ref } from 'vue'
import { onMounted, ref } from 'vue'

import type { PageResult } from '@/typings/api'

export interface TablePagination {
  page: number
  pageSize: number
}

export interface UseTableOptions {
  pageSize?: number
  /** 挂载后立即加载 */
  immediate?: boolean
}

/**
 * 分页列表的公共逻辑：加载、翻页、改每页条数。
 *
 * `fetcher` 由调用方提供，通常是"用当前筛选条件请求某一页"的闭包，
 * 筛选条件变了只要再调一次 search()。
 */
export function useTable<T>(
  fetcher: (pagination: TablePagination) => Promise<PageResult<T>>,
  options: UseTableOptions = {},
) {
  const loading = ref(false)
  const rows = ref([]) as Ref<T[]>
  const total = ref(0)
  const page = ref(1)
  const pageSize = ref(options.pageSize ?? 20)

  async function load() {
    loading.value = true
    try {
      const data = await fetcher({ page: page.value, pageSize: pageSize.value })
      rows.value = data.items
      total.value = data.total
    } finally {
      loading.value = false
    }
  }

  /** 条件变化后回到第一页重新查。 */
  async function search() {
    page.value = 1
    await load()
  }

  async function handlePageChange(next: number) {
    page.value = next
    await load()
  }

  async function handlePageSizeChange(next: number) {
    pageSize.value = next
    await search()
  }

  if (options.immediate) {
    onMounted(load)
  }

  return { loading, rows, total, page, pageSize, load, search, handlePageChange, handlePageSizeChange }
}
