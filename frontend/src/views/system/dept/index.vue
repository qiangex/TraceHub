<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue';
import { watchDebounced } from '@vueuse/core';
import { deleteDept, fetchDeptOptions, fetchDeptTree, fetchUserOptions } from '@/service/api';
import { useAuth } from '@/hooks/business/auth';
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
const isExpandAll = ref(true);
const { hasAuth } = useAuth();

const canAdd = computed(() => hasAuth('system:dept:add'));
const canEdit = computed(() => hasAuth('system:dept:edit'));
const canRemove = computed(() => hasAuth('system:dept:remove'));

const tableThemeOverrides = { borderColor: 'var(--th-line)' };
const statusOptions = [
  { label: '全部状态', value: 'all' },
  { label: '正常', value: '0' },
  { label: '停用', value: '1' }
];

const { columns, data, loading, getData } = useNaiveTable<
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
      canAdd: canAdd.value,
      canEdit: canEdit.value,
      canRemove: canRemove.value,
      onAddChild: openAddChild,
      onEdit: openEdit,
      onRemove: remove
    })
});

const scrollX = computed(() =>
  columns.value.reduce((total, column) => total + Number(column.width ?? column.minWidth ?? 120), 0)
);

const canReset = computed(() => Boolean(keyword.value.trim()) || statusFilter.value !== 'all');
const totalCount = computed(() => countNodes(data.value));

function countNodes(nodes: Api.Dept.Node[]): number {
  return nodes.reduce((sum, node) => sum + 1 + countNodes(node.children), 0);
}

function collectExpandedKeys(nodes: Api.Dept.Node[]): number[] {
  return nodes.flatMap(node => [
    ...(node.children.length ? [node.id] : []),
    ...collectExpandedKeys(node.children)
  ]);
}

/** 搜索、筛选或刷新后按当前展开状态维持树的展开层级。 */
watch(data, rows => {
  if (isExpandAll.value) {
    expandedRowKeys.value = collectExpandedKeys(rows);
  }
});

/** 名称和状态变化后自动查询，防抖避免连续输入时重复请求。 */
watchDebounced([keyword, statusFilter], () => void getData(), { debounce: 300, maxWait: 1000 });

async function loadOptions() {
  const [{ data: depts }, { data: users }] = await Promise.all([
    fetchDeptOptions(),
    fetchUserOptions({ include_inactive: true })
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

function toggleExpandAll() {
  isExpandAll.value = !isExpandAll.value;
  expandedRowKeys.value = isExpandAll.value ? collectExpandedKeys(data.value) : [];
}

function handleExpandedKeysChange(keys: Array<string | number>) {
  expandedRowKeys.value = keys;
  const expandableKeys = collectExpandedKeys(data.value).map(String);
  isExpandAll.value =
    expandableKeys.length > 0 && expandableKeys.every(key => keys.map(String).includes(key));
}

function handleReset() {
  keyword.value = '';
  statusFilter.value = 'all';
}

onMounted(refreshAll);
</script>

<template>
  <div class="flex min-w-0 flex-1 flex-col gap-12px">
    <div class="card flex min-h-0 min-w-0 flex-1 flex-col overflow-hidden">
      <div class="shrink-0 border-b border-line px-16px py-12px max-sm:px-12px">
        <div class="flex flex-wrap items-center justify-between gap-x-8px gap-y-8px">
          <div class="min-w-0">
            <h3 class="m-0 text-14px font-medium text-ink">部门列表</h3>
            <p class="m-0 mt-2px text-12px text-muted">
              共 {{ totalCount }} 条，支持树形层级维护、负责人绑定和部门状态管理。
            </p>
          </div>
          <div class="flex flex-wrap items-center gap-6px">
            <NButton v-if="canAdd" type="primary" size="small" @click="openCreate">
              <template #icon><SvgIcon icon="mdi:plus" /></template>
              新增
            </NButton>
            <NButton quaternary size="small" @click="toggleExpandAll">
              <template #icon>
                <SvgIcon :icon="isExpandAll ? 'mdi:unfold-less-horizontal' : 'mdi:unfold-more-horizontal'" />
              </template>
              展开/折叠
            </NButton>
          </div>
        </div>
      </div>
      <div class="shrink-0 px-16px py-12px max-sm:px-12px">
        <div class="flex flex-wrap items-center gap-x-16px gap-y-10px">
          <div class="flex min-w-0 items-center gap-8px max-sm:w-full">
            <span class="shrink-0 text-12px text-muted whitespace-nowrap">部门名称</span>
            <NInput
              v-model:value="keyword"
              class="w-260px max-sm:min-w-0 max-sm:flex-1"
              size="small"
              clearable
              placeholder="请输入部门名称"
            />
          </div>
          <div class="flex min-w-0 items-center gap-8px max-sm:w-full">
            <span class="shrink-0 text-12px text-muted whitespace-nowrap">状态</span>
            <NSelect
              v-model:value="statusFilter"
              class="w-140px max-sm:min-w-0 max-sm:flex-1"
              size="small"
              :options="statusOptions"
            />
          </div>
          <NButton
            class="max-sm:w-full"
            size="small"
            secondary
            :disabled="!canReset"
            @click="handleReset"
          >
            <template #icon><SvgIcon icon="mdi:backup-restore" /></template>
            重置筛选
          </NButton>
        </div>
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
            :indent="20"
            :row-key="rowKey"
            :scroll-x="scrollX"
            :pagination="false"
            :theme-overrides="tableThemeOverrides"
            @update:expanded-row-keys="handleExpandedKeysChange"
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
