<script setup lang="ts">
import { computed, h, ref, watch } from 'vue';
import type { DataTableRowKey } from 'naive-ui';
import { useAppStore } from '@/store/modules/app';
import ProjectCompactCell from './project-compact-cell.vue';

defineOptions({
  name: 'ProjectCompactTable'
});

interface ProjectTableRow {
  key: string;
  summary: Api.Project.Summary;
  project: Api.Project.ListItem | null;
}

const props = defineProps<{
  summaries: Api.Project.Summary[];
  projects: Api.Project.ListItem[];
}>();

const emit = defineEmits<{
  edit: [summary: Api.Project.Summary];
  toggleStatus: [summary: Api.Project.Summary];
  remove: [summary: Api.Project.Summary];
}>();

const projectMap = computed(() => new Map(props.projects.map(project => [project.id, project])));
const appStore = useAppStore();
const checkedRowKeys = ref<DataTableRowKey[]>([]);
const page = ref(1);
const pageSize = ref(10);
const tableThemeOverrides = { borderColor: 'var(--th-line)' };

const rows = computed<ProjectTableRow[]>(() =>
  props.summaries.map(summary => ({
    key: String(summary.project_id || 'unassigned'),
    summary,
    project: projectMap.value.get(summary.project_id) ?? null
  }))
);

const pagedRows = computed(() => {
  const start = (page.value - 1) * pageSize.value;

  return rows.value.slice(start, start + pageSize.value);
});

const pagination = computed(() => ({
  page: page.value,
  pageSize: pageSize.value,
  itemCount: rows.value.length,
  pageSlot: appStore.isMobile ? 3 : 5,
  showSizePicker: true,
  pageSizes: [10, 15, 20],
  onUpdatePage: (value: number) => {
    page.value = value;
  },
  onUpdatePageSize: (value: number) => {
    pageSize.value = value;
    page.value = 1;
  }
}));

const columns = computed<NaiveUI.TableColumn<ProjectTableRow>[]>(() => [
  {
    type: 'selection',
    width: 44,
    fixed: 'left'
  },
  {
    title: '项目',
    key: 'project',
    width: 280,
    align: 'left',
    titleAlign: 'left',
    render: row => renderCell('project', row)
  },
  {
    title: '负责人',
    key: 'owner',
    width: 96,
    align: 'center',
    titleAlign: 'center',
    render: row => renderCell('owner', row)
  },
  {
    title: '推进情况',
    key: 'progress',
    minWidth: 210,
    align: 'center',
    titleAlign: 'center',
    render: row => renderCell('progress', row)
  },
  {
    title: '风险',
    key: 'risk',
    width: 150,
    align: 'center',
    titleAlign: 'center',
    render: row => renderCell('risk', row)
  },
  {
    title: '操作',
    key: 'actions',
    width: 184,
    align: 'center',
    titleAlign: 'center',
    fixed: 'right',
    render: row => renderCell('actions', row)
  }
]);

const scrollX = computed(() =>
  columns.value.reduce((total, column) => total + Number(column.width ?? column.minWidth ?? 120), 0)
);

function renderCell(kind: 'project' | 'owner' | 'progress' | 'risk' | 'actions', row: ProjectTableRow) {
  return h(ProjectCompactCell, {
    kind,
    summary: row.summary,
    project: row.project,
    onEdit: () => emit('edit', row.summary),
    onToggleStatus: () => emit('toggleStatus', row.summary),
    onRemove: () => emit('remove', row.summary)
  });
}

function rowKey(row: ProjectTableRow) {
  return row.key;
}

watch(
  () => props.summaries,
  () => {
    const keys = new Set(rows.value.map(row => row.key));

    page.value = 1;
    checkedRowKeys.value = checkedRowKeys.value.filter(key => keys.has(String(key)));
  }
);
</script>

<template>
  <div class="card flex min-h-0 min-w-0 flex-1 flex-col overflow-hidden shadow-sm">
    <div
      v-if="checkedRowKeys.length"
      class="flex shrink-0 items-center gap-3 border-b border-line bg-sunken px-4 py-2 text-muted max-sm:px-3"
    >
      <span class="text-12px">
        已选择
        <strong class="font-600 text-primary">{{ checkedRowKeys.length }}</strong>
        个项目
      </span>
      <NButton text size="tiny" @click="checkedRowKeys = []">清除选择</NButton>
    </div>

    <div
      class="mx-4 mt-3 flex min-h-240px min-w-0 flex-1 flex-col overflow-hidden border border-line rd-8px max-sm:mx-3 max-sm:mt-2.5"
    >
      <NDataTable
        v-model:checked-row-keys="checkedRowKeys"
        flex-height
        class="h-full"
        size="small"
        :columns="columns"
        :data="pagedRows"
        :row-key="rowKey"
        :pagination="false"
        :scroll-x="scrollX"
        :theme-overrides="tableThemeOverrides"
        table-layout="fixed"
        :bordered="false"
        :single-line="false"
      />
    </div>

    <footer
      v-if="rows.length"
      class="flex shrink-0 flex-wrap items-center gap-2.5 px-4 pb-3.5 pt-2.5 text-muted max-sm:px-3 max-sm:pb-3"
    >
      <span class="text-12px">共 {{ rows.length }} 个项目</span>
      <NPagination v-bind="pagination" class="ml-auto" />
    </footer>
  </div>
</template>
