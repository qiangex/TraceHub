<script setup lang="ts">
import { NButton, NEmpty, NSpin } from 'naive-ui'
import dayjs from 'dayjs'
import { Plus } from 'lucide-vue-next'
import { computed, onMounted, ref } from 'vue'
import type { LocationQueryRaw } from 'vue-router'

import ItemFormDialog from '@/components/custom/item-form-dialog/index.vue'
import ItemRow from '@/components/custom/item-row/index.vue'
import PageHeader from '@/components/common/page-header/index.vue'
import { OPEN_STATUSES } from '@/constants'
import { useBoolean } from '@/hooks/common/use-boolean'
import { useLoading } from '@/hooks/common/use-loading'
import { fetchItemList, fetchOverview } from '@/service/api'
import { useAuthStore } from '@/store/modules/auth'
import type { Item, Overview } from '@/typings/api'
import { itemChangedBus } from '@/utils/event-bus'

/**
 * 待办中心：只回答"我现在该处理什么"。
 * 顶部三个数字给出量级，下面按三种口径各列一段，链接都指向记录台账并带上筛选参数。
 */
defineOptions({ name: 'inbox' })

interface Bucket {
  key: string
  title: string
  hint: string
  query: LocationQueryRaw
  items: Item[]
}

const authStore = useAuthStore()
const { loading, withLoading } = useLoading()
const { bool: formVisible, setTrue: openForm } = useBoolean()

const overview = ref<Overview | null>(null)

const buckets = ref<Bucket[]>([
  { key: 'overdue', title: '已超期', hint: '过了截止日期还没结束', query: { view: 'overdue' }, items: [] },
  { key: 'due_today', title: '今日到期', hint: '今天该有结果', query: {}, items: [] },
  { key: 'mine', title: '我负责的', hint: '指派给我且未闭环', query: { view: 'mine' }, items: [] },
])

const metrics = computed(() => [
  { label: '未闭环', value: overview.value?.open_total ?? 0, danger: false },
  { label: '已超期', value: overview.value?.overdue ?? 0, danger: true },
  { label: '今日到期', value: overview.value?.due_today ?? 0, danger: false },
])

const isEmpty = computed(() => buckets.value.every((bucket) => bucket.items.length === 0))

async function load() {
  await withLoading(async () => {
    const today = dayjs().format('YYYY-MM-DD')
    const [overviewData, overdue, dueToday, mine] = await Promise.all([
      fetchOverview(),
      fetchItemList({ overdue_only: true, pageSize: 6, sort: 'due_date' }),
      fetchItemList({ due_before: today, due_after: today, pageSize: 6, sort: 'due_date' }),
      fetchItemList({
        assignee_id: authStore.userInfo?.id,
        status: OPEN_STATUSES,
        pageSize: 6,
        sort: '-last_activity_at',
      }),
    ])

    overview.value = overviewData
    buckets.value[0].items = overdue.items
    buckets.value[1].items = dueToday.items
    buckets.value[2].items = mine.items
    // 今日到期的"查看全部"要带上具体日期，链接在渲染时才拼
    buckets.value[1].query = { due_after: today, due_before: today }
  })
}

onMounted(load)
itemChangedBus.on(load)
</script>

<template>
  <div class="page">
    <PageHeader title="待办中心" subtitle="与今天有关的记录，按紧要程度从上往下">
      <template #actions>
        <NButton @click="openForm">
          <template #icon><Plus :size="15" /></template>
          新建记录
        </NButton>
      </template>
    </PageHeader>

    <div class="mb-5 grid gap-4 sm:grid-cols-3">
      <div
        v-for="metric in metrics"
        :key="metric.label"
        class="border border-line border-l-[3px] bg-panel px-5 py-4"
        :class="metric.danger ? 'border-l-danger' : 'border-l-accent'"
        style="border-radius: var(--radius-card)"
      >
        <div class="text-[26px] leading-none font-semibold text-ink tabular">{{ metric.value }}</div>
        <div class="mt-2 text-xs text-muted">{{ metric.label }}</div>
      </div>
    </div>

    <NSpin :show="loading">
      <NEmpty v-if="isEmpty && !loading" class="py-20" description="暂时没有需要处理的记录" />

      <div v-else class="flex flex-col gap-4">
        <section v-for="bucket in buckets" :key="bucket.key" class="card overflow-hidden">
          <header class="flex items-baseline gap-2.5 border-b border-line px-5 py-3.5">
            <h3 class="m-0 text-[15px] font-semibold text-ink">{{ bucket.title }}</h3>
            <span class="text-xs text-muted">{{ bucket.hint }}</span>
            <RouterLink class="ml-auto text-xs" :to="{ name: 'ledger', query: bucket.query }">查看全部</RouterLink>
          </header>

          <p v-if="!bucket.items.length" class="m-0 px-5 py-4 text-center text-xs text-muted">没有</p>
          <div v-else class="py-1.5">
            <ItemRow v-for="item in bucket.items" :key="item.id" :item="item" />
          </div>
        </section>
      </div>
    </NSpin>

    <ItemFormDialog v-model="formVisible" @saved="load" />
  </div>
</template>
