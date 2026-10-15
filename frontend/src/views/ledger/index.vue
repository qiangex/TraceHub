<script setup lang="ts">
import { NButton, NDataTable, NSelect } from 'naive-ui'
import { CalendarDays, Download, Plus } from 'lucide-vue-next'
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'

import PageHeader from '@/components/common/page-header/index.vue'
import ItemFormDialog from '@/components/custom/item-form-dialog/index.vue'
import { ITEM_STATUSES, ITEM_TYPES } from '@/constants'
import { useLedger } from '@/hooks/business/use-ledger'
import { useMetaStore } from '@/store/modules/meta'
import type { Item } from '@/typings/api'

import BatchBar from './modules/batch-bar.vue'
import FilterPanel from './modules/filter-panel.vue'
import { createItemColumns } from './modules/table-columns'

/**
 * 记录台账。
 *
 * 结构：左侧筛选面板 + 右侧列表主区，业务逻辑全在 hooks/business/use-ledger 里。
 */
defineOptions({ name: 'ledger' })

const router = useRouter()
const metaStore = useMetaStore()

const ledger = useLedger()
const formVisible = ref(false)
const editing = ref<Item | null>(null)

const typeOptions = ITEM_TYPES.map((entry) => ({ label: entry.label, value: entry.value }))
const statusOptions = ITEM_STATUSES.map((entry) => ({ label: entry.label, value: entry.value }))
const sortOptions = [
  { label: '最近更新', value: '-updated_at' },
  { label: '创建时间', value: '-created_at' },
  { label: '截止日期', value: 'due_date' },
  { label: '优先级', value: 'priority' },
]

const columns = computed(() =>
  createItemColumns({
    quickView: ledger.quickView.value,
    onChangeStatus: ledger.changeStatus,
    onEdit: openEdit,
    onRemove: ledger.removeItem,
    onRestore: ledger.restoreItemToLedger,
  }),
)

function openCreate() {
  editing.value = null
  formVisible.value = true
}

function openEdit(item: Item) {
  editing.value = item
  formVisible.value = true
}

function rowProps(row: Item) {
  return {
    style: 'cursor: pointer',
    onClick: (event: MouseEvent) => {
      // 勾选框、状态下拉、行内按钮都长在行里，点它们不应该跳详情
      const target = event.target as HTMLElement | null
      if (target?.closest('.n-checkbox, .n-select, .n-button, a, button')) return
      router.push({ name: 'item-detail', params: { id: row.id } })
    },
  }
}

onMounted(() => {
  ledger.applyQuery()
  ledger.load()
})
</script>

<template>
  <div class="page">
    <PageHeader title="记录台账" :subtitle="`${ledger.activeViewLabel.value} · 共 ${ledger.total.value} 条`">
      <template #actions>
        <NButton quaternary @click="ledger.subscribeCalendar">
          <template #icon><CalendarDays :size="15" /></template>
          日历订阅
        </NButton>
        <NButton :disabled="!ledger.total.value" @click="ledger.exportCsv">
          <template #icon><Download :size="15" /></template>
          导出 CSV
        </NButton>
        <NButton type="primary" @click="openCreate">
          <template #icon><Plus :size="15" /></template>
          新建记录
        </NButton>
      </template>
    </PageHeader>

    <div class="flex flex-col gap-4 lg:flex-row lg:items-start lg:gap-5">
      <FilterPanel
        :quick-views="ledger.QUICK_VIEWS"
        :quick-view="ledger.quickView.value"
        :filters="ledger.filters"
        :extra-range-labels="ledger.extraRangeLabels.value"
        :has-filters="ledger.hasFilters.value"
        :project-options="metaStore.projectOptions"
        :user-options="metaStore.userOptions"
        :type-options="typeOptions"
        :status-options="statusOptions"
        @switch-view="ledger.switchView"
        @reset="ledger.resetFilters"
      />

      <div class="card min-w-0 flex-1">
        <div class="flex items-center justify-between gap-4 border-b border-line px-5 py-3">
          <span class="text-[13px] text-muted">共 {{ ledger.total.value }} 条</span>
          <NSelect v-model:value="ledger.filters.sort" style="width: 148px" size="small" :options="sortOptions" />
        </div>

        <!-- 选中记录后才出现，平时不占位置 -->
        <BatchBar
          v-if="ledger.checkedIds.value.length"
          :count="ledger.checkedIds.value.length"
          :pending="ledger.batchPending.value"
          :user-options="metaStore.userOptions"
          :tag-options="metaStore.tagOptions"
          :status-options="statusOptions"
          @change-status="(status) => ledger.runBatch({ status }, '已改状态')"
          @assign-assignee="(id) => ledger.runBatch({ assignee_id: id }, '已改负责人')"
          @add-tag="(id) => ledger.runBatch({ add_tag_ids: [id] }, '已加标签')"
          @clear-assignee="ledger.runBatch({ clear_assignee: true }, '已清空负责人')"
          @mark-done="ledger.runBatch({ status: 'done' }, '已标记完成')"
          @clear="ledger.checkedIds.value = []"
        />

        <NDataTable
          remote
          size="small"
          :bordered="false"
          :columns="columns"
          :data="ledger.rows.value"
          :loading="ledger.loading.value"
          :checked-row-keys="ledger.checkedIds.value"
          :row-props="rowProps"
          :row-key="(row: Item) => row.id"
          :scroll-x="924"
          @update:checked-row-keys="(keys: Array<string | number>) => (ledger.checkedIds.value = keys as number[])"
          :pagination="{
            page: ledger.page.value,
            pageSize: ledger.pageSize.value,
            itemCount: ledger.total.value,
            showSizePicker: true,
            pageSizes: [20, 50, 100],
            'onUpdate:page': ledger.handlePageChange,
            'onUpdate:pageSize': ledger.handlePageSizeChange,
          }"
        />
      </div>
    </div>

    <ItemFormDialog v-model="formVisible" :item="editing" />
  </div>
</template>
