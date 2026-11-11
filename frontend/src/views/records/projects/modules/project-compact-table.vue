<script setup lang="ts">
import { computed, h, ref, watch } from 'vue';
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
  canEdit: boolean;
  canRemove: boolean;
}>();

const emit = defineEmits<{
  edit: [summary: Api.Project.Summary];
  toggleStatus: [summary: Api.Project.Summary];
  remove: [summary: Api.Project.Summary];
}>();

const projectMap = computed(() => new Map(props.projects.map(project => [project.id, project])));
const appStore = useAppStore();
const page = ref(1);
const pageSize = ref(10);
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
    title: '序号',
    key: 'index',
    width: 52,
    align: 'center',
    titleAlign: 'center',
    render: (_row, index) =>
      h(
        'span',
        { class: 'text-12px tabular-nums text-muted' },
        (page.value - 1) * pageSize.value + index + 1
      )
  },
  {
    title: '项目名称',
    key: 'project',
    width: 320,
    align: 'center',
    titleAlign: 'center',
    render: row => renderCell('project', row)
  },
  {
    title: '负责人',
    key: 'owner',
    width: 100,
    align: 'center',
    titleAlign: 'center',
    render: row => renderCell('owner', row)
  },
  {
    title: '创建时间',
    key: 'created',
    width: 120,
    align: 'center',
    titleAlign: 'center',
    render: row => renderCell('created', row)
  },
  {
    title: '闭环进度',
    key: 'progress',
    minWidth: 200,
    align: 'center',
    titleAlign: 'center',
    render: row => renderCell('progress', row)
  },
  {
    title: '风险',
    key: 'risk',
    width: 120,
    align: 'center',
    titleAlign: 'center',
    render: row => renderCell('risk', row)
  },
  {
    title: '操作',
    key: 'actions',
    width: 200,
    align: 'center',
    titleAlign: 'center',
    fixed: 'right',
    render: row => renderCell('actions', row)
  }
]);

const scrollX = computed(() =>
  columns.value.reduce((total, column) => total + Number(column.width ?? column.minWidth ?? 120), 0)
);

function renderCell(
  kind: 'project' | 'owner' | 'created' | 'progress' | 'risk' | 'actions',
  row: ProjectTableRow
) {
  return h(ProjectCompactCell, {
    kind,
    summary: row.summary,
    project: row.project,
    canEdit: props.canEdit,
    canRemove: props.canRemove,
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
    page.value = 1;
  }
);
</script>

<template>
  <div class="card flex min-h-0 min-w-0 flex-1 flex-col overflow-hidden shadow-sm">
    <div
      class="mx-4 mt-3 flex min-h-240px min-w-0 flex-1 flex-col overflow-hidden border border-line rd-8px max-sm:mx-3 max-sm:mt-2.5"
    >
      <NDataTable
        flex-height
        class="h-full"
        size="small"
        :columns="columns"
        :data="pagedRows"
        :row-key="rowKey"
        :pagination="false"
        :scroll-x="scrollX"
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
