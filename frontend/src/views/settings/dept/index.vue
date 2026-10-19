<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue';
import {
  deleteDept,
  fetchDeptOptions,
  fetchDeptTree,
  fetchUserOptions
} from '@/service/api';
import { useNaiveTable } from '@/hooks/common/table';
import SvgIcon from '@/components/custom/svg-icon.vue';
import { createDeptColumns } from './modules/table-columns';
import DeptFormDialog from './modules/dept-form-dialog.vue';

const keyword = ref('');
const statusFilter = ref<'all' | '0' | '1'>('all');
const refreshing = ref(false);
const deptOptions = ref<Api.Dept.Brief[]>([]);
const userOptions = ref<Api.User.Brief[]>([]);
const formVisible = ref(false);
const editing = ref<Api.Dept.Node | null>(null);
const defaultParentId = ref<number | null>(null);
const expandedRowKeys = ref<Array<string | number>>([]);

const tableThemeOverrides = { borderColor: 'var(--th-line)' };
const statusOptions = [
  { label: '全部状态', value: 'all' },
  { label: '正常', value: '0' },
  { label: '停用', value: '1' }
];

const { columns, data, loading, columnChecks, getData } = useNaiveTable<
  Awaited<ReturnType<typeof fetchDeptTree>>,
  Api.Dept.Node
>({
  api: () =>
    fetchDeptTree({
      keyword: keyword.value || undefined,
      status: statusFilter.value === 'all' ? undefined : statusFilter.value
    }),
  transform: response => response.data ?? [],
  immediate: false,
  columns: () =>
    createDeptColumns({
      onAddChild: openAddChild,
      onEdit: openEdit,
      onRemove: remove
    })
});

const scrollX = computed(() =>
  columns.value.reduce((total, column) => total + Number(column.width ?? column.minWidth ?? 120), 0)
);

function collectExpandedKeys(nodes: Api.Dept.Node[]): number[] {
  return nodes.flatMap(node => [
    ...(node.children.length ? [node.id] : []),
    ...collectExpandedKeys(node.children)
  ]);
}

watch(data, rows => {
  expandedRowKeys.value = collectExpandedKeys(rows);
});

async function loadOptions() {
  const [{ data: depts }, { data: users }] = await Promise.all([
    fetchDeptOptions(),
    fetchUserOptions()
  ]);
  deptOptions.value = depts ?? [];
  userOptions.value = users ?? [];
}

async function refreshAll() {
  refreshing.value = true;
  try {
    await Promise.all([loadOptions(), getData()]);
  } finally {
    refreshing.value = false;
  }
}

function rowKey(row: Api.Dept.Node) {
  return row.id;
}

function openCreate() {
  editing.value = null;
  defaultParentId.value = null;
  formVisible.value = true;
}

function openAddChild(row: Api.Dept.Node) {
  editing.value = null;
  defaultParentId.value = row.id;
  formVisible.value = true;
}

function openEdit(row: Api.Dept.Node) {
  editing.value = row;
  defaultParentId.value = row.parent_id;
  formVisible.value = true;
}

function remove(row: Api.Dept.Node) {
  window.$dialog?.warning({
    title: '删除部门',
    content: `确认删除部门「${row.dept_name}」？存在子部门或用户时不能删除。`,
    positiveText: '删除',
    negativeText: '取消',
    onPositiveClick: async () => {
      const { error } = await deleteDept(row.id);
      if (error) return;

      window.$message?.success('已删除');
      await refreshAll();
    }
  });
}

watch([keyword, statusFilter], async () => {
  await getData();
});

onMounted(refreshAll);
</script>

<template>
  <div class="flex min-w-0 flex-1 flex-col">
    <PageHeader>
      <template #left>
        <span class="text-12px text-muted">维护组织层级、负责人和部门状态</span>
      </template>
      <template #actions>
        <NButton type="primary" size="small" @click="openCreate">
          <template #icon><SvgIcon icon="mdi:office-building-plus-outline" /></template>
          新建部门
        </NButton>
      </template>
    </PageHeader>

    <div class="card flex min-h-0 min-w-0 flex-1 flex-col overflow-hidden">
      <div class="flex shrink-0 flex-wrap items-center gap-x-10px gap-y-8px border-b border-line px-16px py-12px">
        <NInput v-model:value="keyword" class="w-full sm:w-260px" size="small" clearable placeholder="部门名称">
          <template #prefix><SvgIcon icon="mdi:magnify" /></template>
        </NInput>
        <NSelect v-model:value="statusFilter" class="w-full sm:w-130px" size="small" :options="statusOptions" />
        <TableColumnSetting v-model:columns="columnChecks" class="ml-auto" />
      </div>

      <div class="flex min-h-0 flex-1 flex-col px-16px pb-16px pt-14px max-sm:px-12px">
        <div class="min-h-240px flex-1 overflow-hidden rd-10px border border-line">
          <NDataTable
            v-model:expanded-row-keys="expandedRowKeys"
            flex-height
            size="small"
            class="h-full"
            :bordered="false"
            :single-line="false"
            :columns="columns"
            :data="data"
            :loading="loading || refreshing"
            :row-key="rowKey"
            :scroll-x="scrollX"
            :pagination="false"
            :theme-overrides="tableThemeOverrides"
          >
            <template #empty>
              <p class="m-0 py-16px text-center text-12px text-muted">没有匹配的部门</p>
            </template>
          </NDataTable>
        </div>
      </div>
    </div>

    <DeptFormDialog
      v-model:visible="formVisible"
      :dept="editing"
      :default-parent-id="defaultParentId"
      :dept-options="deptOptions"
      :user-options="userOptions"
      @saved="refreshAll"
    />
  </div>
</template>
