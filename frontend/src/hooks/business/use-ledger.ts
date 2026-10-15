import { computed, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { OPEN_STATUSES } from '@/constants'
import { LedgerView } from '@/enum'
import { useTable } from '@/hooks/common/use-table'
import {
  batchUpdateItems,
  changeItemStatus,
  deleteItem,
  exportItems,
  fetchCalendarStatus,
  fetchItemList,
  restoreItem,
} from '@/service/api'
import { useAuthStore } from '@/store/modules/auth'
import type { Item, ItemBatchPayload, ItemFilters, ItemStatus, ItemType } from '@/typings/api'
import { copyText, downloadBlob } from '@/utils/common'
import { itemChangedBus } from '@/utils/event-bus'
import { confirmDialog, message } from '@/utils/feedback'

/** 台账筛选面板上的条件（其余维度靠快捷视图和外部链接带进来）。 */
interface LedgerFilterState {
  q: string
  project_id: number | null
  type: ItemType[]
  status: ItemStatus[]
  assignee_id: number | null
  sort: string
}

/**
 * 记录台账的全部业务逻辑：筛选、查询、导出、批量、日历订阅。
 *
 * 页面组件只负责画界面，状态和副作用都收在这里，
 * 这样"链接带参数进来"和"用户在面板上改条件"两条路径能共用同一份查询构造逻辑。
 */
export function useLedger() {
  const route = useRoute()
  const router = useRouter()
  const authStore = useAuthStore()

  const quickView = ref<LedgerView>(LedgerView.All)
  /** 由外部链接带进来、但不在面板上展示的时间条件（智能问答、周报、待办中心） */
  const extraRange = ref<ItemFilters>({})
  const checkedIds = ref<number[]>([])
  const batchPending = ref(false)

  const filters = reactive<LedgerFilterState>({
    q: '',
    project_id: null,
    type: [],
    status: [],
    assignee_id: null,
    sort: '-updated_at',
  })

  const table = useTable<Item>(({ page, pageSize }) =>
    fetchItemList({ ...buildParams(), page, pageSize }),
  )

  const VIEW_LABELS: Record<LedgerView, { label: string; hint: string }> = {
    [LedgerView.All]: { label: '全部记录', hint: '所有未删除的记录' },
    [LedgerView.Mine]: { label: '我负责的', hint: '指派给我、且未闭环' },
    [LedgerView.Overdue]: { label: '已超期', hint: '过了截止日期还没结束' },
    [LedgerView.Trash]: { label: '回收站', hint: '已删除，可恢复' },
  }

  const QUICK_VIEWS = [
    { key: LedgerView.All, ...VIEW_LABELS[LedgerView.All] },
    { key: LedgerView.Mine, ...VIEW_LABELS[LedgerView.Mine] },
    { key: LedgerView.Overdue, ...VIEW_LABELS[LedgerView.Overdue] },
    { key: LedgerView.Trash, ...VIEW_LABELS[LedgerView.Trash] },
  ]

  const activeViewLabel = computed(() => VIEW_LABELS[quickView.value].label)

  /** 当前生效的查询条件：列表、导出、批量之后刷新都用同一份。 */
  function buildParams(): ItemFilters {
    const params: ItemFilters = {
      ...extraRange.value,
      q: filters.q || undefined,
      project_id: filters.project_id,
      type: filters.type.length ? filters.type : undefined,
      status: filters.status.length ? filters.status : undefined,
      assignee_id: filters.assignee_id,
      sort: filters.sort,
    }

    if (quickView.value === LedgerView.Mine) {
      params.assignee_id = filters.assignee_id ?? authStore.userInfo?.id ?? null
      // "未闭环"是这个视图的定义，筛选面板里显式选了状态就以面板为准
      params.status = filters.status.length ? filters.status : OPEN_STATUSES
    }
    if (quickView.value === LedgerView.Overdue) params.overdue_only = true
    if (quickView.value === LedgerView.Trash) params.deleted = true

    return params
  }

  /** 额外条件不在面板里，但必须让人看得见，否则"为什么少了几条"没法解释。 */
  const extraRangeLabels = computed(() => {
    const range = extraRange.value
    const lines: string[] = []
    const pair = (from?: string | null, to?: string | null) => `${from ?? '不限'} ~ ${to ?? '不限'}`
    if (range.created_after || range.created_before) {
      lines.push(`提出时间 ${pair(range.created_after, range.created_before)}`)
    }
    if (range.completed_after || range.completed_before) {
      lines.push(`完成时间 ${pair(range.completed_after, range.completed_before)}`)
    }
    if (range.due_after || range.due_before) lines.push(`截止日期 ${pair(range.due_after, range.due_before)}`)
    return lines
  })

  const hasFilters = computed(
    () =>
      Boolean(filters.q || filters.project_id || filters.type.length || filters.status.length || filters.assignee_id) ||
      Object.values(extraRange.value).some((value) => value !== null && value !== undefined),
  )

  async function load() {
    checkedIds.value = []
    await table.load()
  }

  /** 面板条件变化后回到第一页；关键词输入另外做防抖。 */
  async function search() {
    checkedIds.value = []
    await table.search()
  }

  /** 把 URL 上的筛选条件搬进状态。外部链接（问答、周报、待办中心）都走这里。 */
  function applyQuery() {
    const query = route.query
    const readString = (key: string) => (typeof query[key] === 'string' ? (query[key] as string) : null)
    const readArray = <T extends string>(key: string): T[] => {
      const value = query[key]
      if (typeof value === 'string') return [value as T]
      if (Array.isArray(value)) return value.filter((entry): entry is string => typeof entry === 'string') as T[]
      return []
    }

    filters.q = readString('q') ?? ''
    filters.project_id = readString('project_id') ? Number(query.project_id) : null
    filters.type = readArray<ItemType>('type')
    filters.status = readArray<ItemStatus>('status')
    filters.assignee_id = readString('assignee_id') ? Number(query.assignee_id) : null

    const view = readString('view')
    if (view === LedgerView.Mine || view === LedgerView.Overdue || view === LedgerView.Trash) {
      quickView.value = view
    } else if (query.overdue_only === '1') {
      quickView.value = LedgerView.Overdue
    } else {
      quickView.value = LedgerView.All
    }

    extraRange.value = {
      due_after: readString('due_after'),
      due_before: readString('due_before'),
      created_after: readString('created_after'),
      created_before: readString('created_before'),
      completed_after: readString('completed_after'),
      completed_before: readString('completed_before'),
    }
  }

  async function switchView(view: LedgerView) {
    quickView.value = view
    filters.assignee_id = null
    filters.status = []
    await search()
  }

  async function resetFilters() {
    filters.q = ''
    filters.project_id = null
    filters.type = []
    filters.status = []
    filters.assignee_id = null
    filters.sort = '-updated_at'
    quickView.value = LedgerView.All
    extraRange.value = {}
    await router.replace({ name: 'ledger', query: {} })
    await search()
  }

  async function exportCsv() {
    const { blob, filename } = await exportItems(buildParams())
    downloadBlob(blob, filename)
    message()?.success('已导出 CSV')
  }

  /** 日历订阅：地址带只读令牌，加到系统日历里就能看到每条记录的截止日期。 */
  async function subscribeCalendar() {
    const status = await fetchCalendarStatus()
    if (!status.enabled || !status.url) {
      message()?.warning('后端未配置 CALENDAR_TOKEN，日历订阅未开启')
      return
    }

    const url = `${window.location.origin}${status.url}`
    if (await copyText(url)) {
      message()?.success('订阅地址已复制（全部未闭环记录）')
      return
    }
    window.prompt('复制这个地址，加到日历应用里：', url)
  }

  async function changeStatus(item: Item, status: ItemStatus) {
    await changeItemStatus(item.id, status)
    message()?.success('状态已更新')
    await load()
  }

  async function removeItem(item: Item) {
    const ok = await confirmDialog({
      title: '删除记录',
      content: `确定删除 ${item.code}「${item.title}」？可以稍后从回收站恢复。`,
      positiveText: '删除',
      danger: true,
    })
    if (!ok) return

    await deleteItem(item.id)
    message()?.success('已移入回收站')
    await load()
  }

  async function restoreItemToLedger(item: Item) {
    await restoreItem(item.id)
    message()?.success('已恢复')
    await load()
  }

  /** 批量操作统一入口：跑完刷新列表并清空选择。 */
  async function runBatch(payload: Omit<ItemBatchPayload, 'ids'>, describe: string) {
    if (!checkedIds.value.length) return

    batchPending.value = true
    try {
      const result = await batchUpdateItems({ ids: checkedIds.value, ...payload })
      message()?.success(`${describe}：${result.updated} 条`)
      if (result.missing.length) {
        message()?.warning(`${result.missing.length} 条记录已不存在，已跳过`)
      }
      await load()
    } finally {
      batchPending.value = false
    }
  }

  /** 关键词防抖：边打字边查会把后端打满。 */
  let searchTimer: number | undefined
  watch(
    () => filters.q,
    () => {
      window.clearTimeout(searchTimer)
      searchTimer = window.setTimeout(search, 350)
    },
  )

  watch(
    () => [filters.project_id, filters.type, filters.status, filters.assignee_id, filters.sort],
    search,
    { deep: true },
  )

  watch(() => route.query, applyQuery)

  // 别处新建 / 修改了记录，台账跟着刷新
  itemChangedBus.on(load)

  return {
    ...table,
    QUICK_VIEWS,
    filters,
    quickView,
    activeViewLabel,
    extraRangeLabels,
    hasFilters,
    checkedIds,
    batchPending,
    applyQuery,
    load,
    search,
    switchView,
    resetFilters,
    exportCsv,
    subscribeCalendar,
    changeStatus,
    removeItem,
    restoreItemToLedger,
    runBatch,
  }
}
