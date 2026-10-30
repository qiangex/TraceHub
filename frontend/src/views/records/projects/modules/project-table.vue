<script setup lang="ts">
import { computed, h } from 'vue';
import ProjectCell from './project-cell.vue';
import { riskOf } from './project-metrics';
import { projectStatusOf } from './project-status';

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
const rows = computed<ProjectTableRow[]>(() =>
  props.summaries.map(summary => ({
    key: String(summary.project_id || 'unassigned'),
    summary,
    project: projectMap.value.get(summary.project_id) ?? null
  }))
);

const columns = computed<NaiveUI.TableColumn<ProjectTableRow>[]>(() => [
  {
    title: '项目',
    key: 'project',
    width: 320,
    align: 'center',
    titleAlign: 'center',
    render: row => renderCell('project', row)
  },
  {
    title: '推进情况',
    key: 'health',
    minWidth: 260,
    align: 'center',
    titleAlign: 'center',
    render: row => renderCell('health', row)
  },
  {
    title: '风险',
    key: 'risk',
    width: 160,
    align: 'center',
    titleAlign: 'center',
    render: row => renderCell('risk', row)
  },
  {
    title: '操作',
    key: 'actions',
    width: 180,
    align: 'center',
    titleAlign: 'center',
    fixed: 'right',
    render: row => renderCell('actions', row)
  }
]);

const scrollX = computed(() =>
  columns.value.reduce((total, column) => total + Number(column.width ?? column.minWidth ?? 120), 0)
);

function renderCell(kind: 'project' | 'health' | 'risk' | 'actions', row: ProjectTableRow) {
  return h(ProjectCell, {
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

function rowClassName(row: ProjectTableRow) {
  const risk = riskOf(row.summary);
  const classes = ['project-table__row', `project-table__row--${risk}`];

  if (!row.project) classes.push('project-table__row--ghost');
  if (projectStatusOf(row.project?.status) === 'archived') classes.push('project-table__row--archived');

  return classes.join(' ');
}
</script>

<template>
  <div class="project-table-shell">
    <NDataTable
      class="project-table"
      size="small"
      :columns="columns"
      :data="rows"
      :row-key="rowKey"
      :row-class-name="rowClassName"
      :pagination="false"
      :scroll-x="scrollX"
      table-layout="fixed"
      :bordered="false"
      :single-line="false"
    />
  </div>
</template>

<style scoped>
.project-table-shell {
  min-width: 0;
}

.project-table :deep(.n-data-table-th) {
  height: 33px;
  padding: 8px 10px;
  background: color-mix(in srgb, var(--th-sunken) 52%, var(--th-panel));
  color: var(--th-muted);
  font-size: 10.5px;
  font-weight: 600;
  letter-spacing: 0.025em;
}

.project-table :deep(.n-data-table-th__title-wrapper) {
  justify-content: center;
}

.project-table :deep(.n-data-table-th__title) {
  flex: none;
}

.project-table :deep(.n-data-table-td) {
  padding: 18px 14px;
  background: var(--th-panel);
  vertical-align: middle;
}

.project-table :deep(.project-table__row:hover .n-data-table-td) {
  background: color-mix(in srgb, var(--th-panel) 82%, rgb(var(--primary-color)) 4%);
}

.project-table :deep(.project-table__row--ghost .n-data-table-td) {
  background: color-mix(in srgb, var(--th-sunken) 72%, var(--th-panel));
}

.project-table :deep(.project-table__row--ghost:hover .n-data-table-td) {
  background: color-mix(in srgb, var(--th-sunken) 82%, var(--th-panel));
}

.project-table :deep(.project-table__row--archived .n-data-table-td) {
  opacity: 0.76;
}

.project-table :deep(.project-table__row--danger .n-data-table-td:first-child) {
  box-shadow: inset 3px 0 var(--th-danger);
}

.project-table :deep(.project-table__row--warn .n-data-table-td:first-child) {
  box-shadow: inset 3px 0 var(--th-warn);
}

.project-table :deep(.project-table__row--steady .n-data-table-td:first-child) {
  box-shadow: inset 3px 0 rgb(var(--primary-color));
}

.project-table :deep(.project-table__row--done .n-data-table-td:first-child) {
  box-shadow: inset 3px 0 var(--th-ok);
}
</style>
