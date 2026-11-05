<script setup lang="ts">
import { computed, onMounted, ref } from 'vue';
import { useBoolean, useLoading } from '@sa/hooks';
import { deleteProject, fetchProjectSummary, fetchProjects, updateProject } from '@/service/api';
import { useMetaStore } from '@/store/modules/meta';
import ProjectFormDialog from './modules/project-form-dialog.vue';
import { RISK_META, openCount, riskOf } from './modules/project-metrics';
import { projectStatusOf } from './modules/project-status';
import ProjectTable from './modules/project-table.vue';

type ProjectView = 'active' | 'archived' | 'all';

/**
 * 项目管理：先看整体健康度，再按项目找到需要处理的记录。
 *
 * 台账负责处理单条记录，这个页面负责项目组合分诊，所以主体使用紧凑项目表，
 * 未闭环、超期等数字可以直接带入已经筛好的台账。
 */
const metaStore = useMetaStore();
const { loading, startLoading, endLoading } = useLoading();
const { bool: formVisible, setTrue: openForm } = useBoolean();

const summaries = ref<Api.Project.Summary[]>([]);
const projects = ref<Api.Project.ListItem[]>([]);
const editing = ref<Api.Project.ListItem | null>(null);

const statusView = ref<ProjectView>('all');
const keyword = ref('');
const ownerId = ref<number | null>(null);
const deptId = ref<number | null>(null);
const attentionOnly = ref(false);

const projectMap = computed(() => new Map(projects.value.map(project => [project.id, project])));

function projectOf(summary: Api.Project.Summary) {
  return projectMap.value.get(summary.project_id) ?? null;
}

function needsAttention(summary: Api.Project.Summary) {
  const risk = riskOf(summary);
  return risk === 'danger' || risk === 'warn';
}

/** 旧数据或特殊桶没有项目主数据时，归在“进行中”里，避免记录从此消失。 */
function matchesStatus(summary: Api.Project.Summary) {
  if (statusView.value === 'all') return true;

  const project = projectOf(summary);
  if (!project) return statusView.value === 'active';

  return projectStatusOf(project.status) === statusView.value;
}

const activeProjectCount = computed(
  () => projects.value.filter(project => projectStatusOf(project.status) === 'active').length
);
const archivedProjectCount = computed(
  () => projects.value.filter(project => projectStatusOf(project.status) === 'archived').length
);

const statusScoped = computed(() => summaries.value.filter(matchesStatus));

const ownerOptions = computed(() => {
  const owners = new Map<number, string>();

  projects.value.forEach(project => {
    if (project.owner) owners.set(project.owner.id, project.owner.display_name);
  });

  return [...owners].map(([value, label]) => ({ value, label })).sort((a, b) => a.label.localeCompare(b.label, 'zh-CN'));
});

const deptOptions = computed(() => {
  const depts = new Map<number, string>();

  projects.value.forEach(project => {
    if (project.dept_id && project.dept_name) depts.set(project.dept_id, project.dept_name);
  });

  return [...depts].map(([value, label]) => ({ value, label })).sort((a, b) => a.label.localeCompare(b.label, 'zh-CN'));
});

/** 有麻烦的排前面，风险同级时看未闭环量；未归类沉到最后。 */
function compare(a: Api.Project.Summary, b: Api.Project.Summary) {
  if (!a.project_id !== !b.project_id) return a.project_id ? -1 : 1;

  const rank = RISK_META[riskOf(b)].rank - RISK_META[riskOf(a)].rank;
  if (rank) return rank;

  return openCount(b) - openCount(a) || a.name.localeCompare(b.name, 'zh-Hans-CN');
}

const visible = computed(() => {
  const term = keyword.value.trim().toLowerCase();

  return statusScoped.value
    .filter(summary => {
      const project = projectOf(summary);

      if (ownerId.value !== null && project?.owner?.id !== ownerId.value) return false;
      if (deptId.value !== null && (project?.dept_id ?? summary.dept_id) !== deptId.value) return false;
      if (attentionOnly.value && !needsAttention(summary)) return false;

      if (!term) return true;

      return [summary.name, project?.description, project?.owner?.display_name, project?.dept_name, summary.dept_name]
        .filter(Boolean)
        .some(value => String(value).toLowerCase().includes(term));
    })
    .sort(compare);
});

const hasRefinements = computed(
  () => Boolean(keyword.value.trim() || ownerId.value !== null || deptId.value !== null || attentionOnly.value)
);
const canReset = computed(() => statusView.value !== 'all' || hasRefinements.value);
const riskCount = computed(() => statusScoped.value.filter(needsAttention).length);

const emptyState = computed(() => {
  if (hasRefinements.value) {
    return {
      title: '没有符合条件的项目',
      hint: '可以清空搜索或筛选条件后再看。'
    };
  }

  if (statusView.value === 'archived') {
    return {
      title: '还没有已归档项目',
      hint: '项目结束后可以归档，历史记录和统计仍会保留。'
    };
  }

  if (statusView.value === 'active') {
    return {
      title: '还没有进行中的项目',
      hint: '可以在“已归档”中恢复项目，或者新建一个项目。'
    };
  }

  return {
    title: '还没有项目',
    hint: '建好项目后，未闭环、超期和停滞情况会集中显示在这里。'
  };
});

async function load() {
  startLoading();
  try {
    await metaStore.load();
    const [summaryRes, projectRes] = await Promise.all([fetchProjectSummary(), fetchProjects(true)]);

    summaries.value = summaryRes.data ?? [];
    projects.value = projectRes.data ?? [];
  } finally {
    endLoading();
  }
}

function openCreate() {
  editing.value = null;
  openForm();
}

function openEdit(summary: Api.Project.Summary) {
  const project = projectOf(summary);

  if (!project) return;

  editing.value = project;
  openForm();
}

async function handleSaved() {
  await metaStore.load(true);
  await load();
}

async function applyProjectStatus(summary: Api.Project.Summary, nextStatus: 'active' | 'archived') {
  const { error } = await updateProject(summary.project_id, { status: nextStatus });

  if (error) return;

  window.$message?.success(nextStatus === 'archived' ? '项目已归档' : '项目已恢复');
  await handleSaved();
}

function toggleProjectStatus(summary: Api.Project.Summary) {
  const project = projectOf(summary);

  if (!project) return;

  const nextStatus = projectStatusOf(project.status) === 'archived' ? 'active' : 'archived';
  const archiving = nextStatus === 'archived';

  window.$dialog?.warning({
    title: archiving ? '归档项目' : '恢复项目',
    content: archiving
      ? `确认归档「${summary.name}」？项目下的记录和历史统计都会保留，可在“已归档”中恢复。`
      : `确认恢复「${summary.name}」为进行中项目？`,
    positiveText: archiving ? '确认归档' : '确认恢复',
    negativeText: '取消',
    onPositiveClick: async () => {
      await applyProjectStatus(summary, nextStatus);
    }
  });
}

function remove(summary: Api.Project.Summary) {
  window.$dialog?.warning({
    title: '删除项目',
    content: `确认删除项目「${summary.name}」？项目下的记录不会被删除，只会变成“未归类”。`,
    positiveText: '删除',
    negativeText: '取消',
    onPositiveClick: async () => {
      const { error } = await deleteProject(summary.project_id);

      if (error) return;

      window.$message?.success('已删除');
      await handleSaved();
    }
  });
}

function resetFilters() {
  statusView.value = 'all';
  keyword.value = '';
  ownerId.value = null;
  deptId.value = null;
  attentionOnly.value = false;
}

onMounted(load);
</script>

<template>
  <div class="th-page flex flex-1 flex-col">
    <section class="project-workbench card flex flex-1 flex-col">
      <div class="project-topbar">
        <NRadioGroup v-model:value="statusView" size="small">
          <NRadioButton value="all">全部</NRadioButton>
          <NRadioButton value="active">进行中 {{ activeProjectCount }}</NRadioButton>
          <NRadioButton value="archived">已归档 {{ archivedProjectCount }}</NRadioButton>
        </NRadioGroup>
        <span class="text-12px text-muted">{{ visible.length }} 个项目</span>
        <NButton class="project-topbar__action" type="primary" @click="openCreate">
          <template #icon><SvgIcon icon="mdi:plus" /></template>
          新建项目
        </NButton>
      </div>

      <div v-if="summaries.length" class="project-toolbar">
        <NInput
          v-model:value="keyword"
          class="project-toolbar__search"
          size="small"
          clearable
          placeholder="搜索项目、描述、负责人或部门"
        >
          <template #prefix><SvgIcon icon="mdi:magnify" /></template>
        </NInput>

        <NSelect
          v-model:value="ownerId"
          class="project-toolbar__select"
          size="small"
          :options="ownerOptions"
          placeholder="全部负责人"
          clearable
          filterable
        />
        <NSelect
          v-model:value="deptId"
          class="project-toolbar__select"
          size="small"
          :options="deptOptions"
          placeholder="全部部门"
          clearable
          filterable
        />
        <NCheckbox v-model:checked="attentionOnly">
          仅看风险
          <span v-if="riskCount" class="ml-3px text-11px text-muted">{{ riskCount }}</span>
        </NCheckbox>
        <NButton size="small" secondary :disabled="!canReset" @click="resetFilters">
          <template #icon><SvgIcon icon="mdi:backup-restore" /></template>
          重置
        </NButton>
      </div>

      <NSpin :show="loading" class="flex flex-1 flex-col">
        <div v-if="visible.length" class="project-list">
          <ProjectTable
            :summaries="visible"
            :projects="projects"
            @edit="openEdit"
            @toggle-status="toggleProjectStatus"
            @remove="remove"
          />
        </div>

        <div v-else-if="!loading" class="project-empty">
          <span class="project-empty__icon">
            <SvgIcon :icon="hasRefinements ? 'mdi:filter-remove-outline' : 'mdi:folder-plus-outline'" />
          </span>
          <div>
            <h3>{{ emptyState.title }}</h3>
            <p>{{ emptyState.hint }}</p>
          </div>
          <NButton v-if="canReset" size="small" secondary @click="resetFilters">清除筛选</NButton>
          <NButton v-else type="primary" @click="openCreate">新建第一个项目</NButton>
        </div>
      </NSpin>
    </section>

    <ProjectFormDialog v-model:visible="formVisible" :project="editing" @saved="handleSaved" />
  </div>
</template>

<style src="./modules/project-theme.css"></style>

<style scoped>
.project-workbench {
  overflow: hidden;
}

.project-topbar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 9px;
  padding: 12px 16px;
  border-bottom: 1px solid var(--th-line);
}

.project-topbar__action {
  margin-inline-start: auto;
}

.project-toolbar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 9px;
  padding: 12px 14px;
  border-bottom: 1px solid var(--th-line);
}

.project-toolbar__search {
  width: min(360px, 100%);
}

.project-toolbar__select {
  width: 150px;
}

.project-empty {
  display: flex;
  flex: 1;
  align-items: center;
  gap: 14px;
  min-height: 150px;
  padding: 28px;
}

.project-empty__icon {
  display: grid;
  width: 42px;
  height: 42px;
  flex: none;
  place-items: center;
  border: 1px dashed var(--th-line-strong);
  border-radius: 12px;
  background: var(--th-sunken);
  color: var(--th-muted);
  font-size: 21px;
}

.project-empty h3 {
  margin: 0;
  color: var(--th-ink);
  font-size: 14px;
  font-weight: 650;
}

.project-empty p {
  margin: 3px 0 0;
  color: var(--th-muted);
  font-size: 12px;
  line-height: 18px;
}

.project-empty .n-button {
  margin-inline-start: auto;
}

@media (max-width: 760px) {
  .project-topbar__action {
    width: 100%;
    margin-inline-start: 0;
  }

  .project-toolbar {
    align-items: stretch;
  }

  .project-toolbar__search,
  .project-toolbar__select {
    width: 100%;
  }

  .project-empty {
    min-height: 170px;
    flex-wrap: wrap;
    align-items: flex-start;
    padding: 22px;
  }

  .project-empty .n-button {
    margin-inline-start: 56px;
  }
}
</style>
