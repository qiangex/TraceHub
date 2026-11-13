<script setup lang="ts">
import { computed, onActivated, onMounted, ref } from 'vue';
import { useBoolean, useLoading } from '@sa/hooks';
import { deleteProject, fetchProjectSummaries, fetchProjects, updateProject } from '@/service/api';
import { useMetaStore } from '@/store/modules/meta';
import { useAuth } from '@/hooks/business/use-auth';
import { useQueryEnum } from '@/hooks/common/route-query';
import { PERM_PROJECT_ADD, PERM_PROJECT_EDIT, PERM_PROJECT_REMOVE } from '@/constants/permissions';
import { openCount } from '@/utils/project';
import ProjectCard from './components/project-card.vue';
import ProjectCompactTable from './components/project-compact-table.vue';
import ProjectFormDialog from './components/project-form-dialog.vue';
import { RISK_META, riskOf } from './modules/project-metrics';
import { projectStatusOf } from './modules/project-status';

/**
 * 项目管理：先看组合健康度，再按项目进入对应台账。
 *
 * 项目卡片承担“分诊”职责，台账仍负责处理单条记录；风险、未闭环和状态构成
 * 都围绕项目聚合，避免把项目管理页做成另一张记录表。
 */
const metaStore = useMetaStore();
const { hasAuth } = useAuth();
const { loading, startLoading, endLoading } = useLoading();
const { bool: formVisible, setTrue: openForm } = useBoolean();
const canAdd = computed(() => hasAuth(PERM_PROJECT_ADD));
const canEdit = computed(() => hasAuth(PERM_PROJECT_EDIT));
const canRemove = computed(() => hasAuth(PERM_PROJECT_REMOVE));
let firstActivation = true;

const summaries = ref<Api.Project.Summary[]>([]);
const projects = ref<Api.Project.ListItem[]>([]);
const editing = ref<Api.Project.ListItem | null>(null);
const loadError = ref(false);

const statusView = useQueryEnum('status', ['all', 'active', 'archived'] as const, 'all');
const viewMode = useQueryEnum('layout', ['cards', 'table'] as const, 'cards');
const keyword = ref('');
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

const portfolio = computed(() =>
  statusScoped.value.reduce(
    (totals, summary) => ({
      total: totals.total + summary.total,
      open: totals.open + openCount(summary),
      overdue: totals.overdue + summary.overdue,
      stale: totals.stale + summary.stale,
      attention: totals.attention + (needsAttention(summary) ? 1 : 0)
    }),
    { total: 0, open: 0, overdue: 0, stale: 0, attention: 0 }
  )
);

/** 有麻烦的排前面，风险同级时看未闭环量；未归类沉到最后。 */
function compare(left: Api.Project.Summary, right: Api.Project.Summary) {
  if (!left.project_id !== !right.project_id) return left.project_id ? -1 : 1;

  const rank = RISK_META[riskOf(right)].rank - RISK_META[riskOf(left)].rank;
  if (rank) return rank;

  return openCount(right) - openCount(left) || left.name.localeCompare(right.name, 'zh-Hans-CN');
}

const visible = computed(() => {
  const term = keyword.value.trim().toLowerCase();

  return statusScoped.value
    .filter(summary => {
      const project = projectOf(summary);

      if (attentionOnly.value && !needsAttention(summary)) return false;

      if (!term) return true;

      return [summary.name, project?.description, project?.owner?.display_name, project?.dept_name, summary.dept_name]
        .filter(Boolean)
        .some(value => String(value).toLowerCase().includes(term));
    })
    .sort(compare);
});
const hasUnassignedVisible = computed(() => visible.value.some(summary => !summary.project_id));

const hasRefinements = computed(() => Boolean(keyword.value.trim() || attentionOnly.value));
const canReset = computed(() => statusView.value !== 'all' || hasRefinements.value);
const riskCount = computed(() => statusScoped.value.filter(needsAttention).length);

const scopeLabel = computed(() => {
  if (statusView.value === 'archived') return '已归档项目';
  if (statusView.value === 'active') return '进行中项目';

  return '全部项目';
});

const overviewTitle = computed(() => {
  if (!summaries.value.length) return '建立第一个项目';
  if (statusView.value === 'archived') return `${archivedProjectCount.value} 个项目已归档`;
  if (statusView.value === 'active') return `${activeProjectCount.value} 个项目正在推进`;
  if (activeProjectCount.value) return `${activeProjectCount.value} 个项目正在推进`;

  return `${archivedProjectCount.value} 个项目已归档`;
});

const overviewDescription = computed(() => {
  if (!summaries.value.length) {
    return '项目是记录的归口。建好项目后，未闭环、超期和停滞情况会集中显示在这里。';
  }

  const facts = [`${portfolio.value.total} 条记录`, `${portfolio.value.open} 条未闭环`];

  if (portfolio.value.overdue) facts.push(`${portfolio.value.overdue} 条超期`);
  if (portfolio.value.stale) facts.push(`${portfolio.value.stale} 条长期停滞`);

  const attention = portfolio.value.attention
    ? `，其中 ${portfolio.value.attention} 个项目需要优先处理`
    : '，当前没有明显的风险信号';

  return `当前范围共 ${facts.join('，')}${attention}。`;
});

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
    const [summaryRes, projectRes] = await Promise.all([fetchProjectSummaries(), fetchProjects(true)]);

    loadError.value = Boolean(summaryRes.error || projectRes.error);
    if (summaryRes.data) summaries.value = summaryRes.data;
    if (projectRes.data) projects.value = projectRes.data;
  } finally {
    endLoading();
  }
}

function openCreate() {
  if (!canAdd.value) return;

  editing.value = null;
  openForm();
}

function openEdit(summary: Api.Project.Summary) {
  if (!canEdit.value) return;

  const project = projectOf(summary);

  if (!project) return;

  editing.value = project;
  openForm();
}

async function handleSaved() {
  await metaStore.load(true);
  await load();
}

async function applyProjectStatus(summary: Api.Project.Summary, nextStatus: Api.Project.Status) {
  const { error } = await updateProject(summary.project_id, { status: nextStatus });

  if (error) return;

  window.$message?.success(nextStatus === 'archived' ? '项目已归档' : '项目已恢复');
  await handleSaved();
}

function toggleProjectStatus(summary: Api.Project.Summary) {
  if (!canEdit.value) return;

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
  if (!canRemove.value) return;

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
  attentionOnly.value = false;
}

onMounted(load);
onActivated(() => {
  // 首次挂载已经由 onMounted 拉取；这里只处理从其他标签页切回来的情况。
  if (firstActivation) {
    firstActivation = false;
    return;
  }

  void load();
});
</script>

<template>
  <div class="th-page th-projects flex min-h-0 flex-1 flex-col">
    <PageHeader v-if="summaries.length" class="shrink-0">
      <template #left>
        <NRadioGroup v-model:value="statusView" size="small">
          <NRadioButton value="all">全部 {{ projects.length }}</NRadioButton>
          <NRadioButton value="active">进行中 {{ activeProjectCount }}</NRadioButton>
          <NRadioButton value="archived">已归档 {{ archivedProjectCount }}</NRadioButton>
        </NRadioGroup>
        <span class="text-12px text-muted">
          {{ visible.length }} 个项目<template v-if="hasUnassignedVisible">（含未归类）</template>
        </span>
        <NTag v-if="portfolio.attention" size="small" type="error" :bordered="false">
          {{ portfolio.attention }} 个需关注
        </NTag>
      </template>
    </PageHeader>

    <div
      v-if="loadError && summaries.length"
      class="mb-3 flex shrink-0 flex-wrap items-center gap-2.5 border border-warn/30 rd-8px bg-warn-soft px-3.5 py-2.5 text-12px"
      role="status"
    >
      <SvgIcon class="text-15px text-warn" icon="mdi:cloud-alert-outline" />
      <span class="text-ink-soft">刷新失败，当前显示的是上次加载结果。</span>
      <NButton class="ml-auto" size="tiny" secondary @click="load">重试</NButton>
    </div>

    <PageError
      v-if="loadError && !summaries.length"
      class="flex-1"
      title="项目数据加载失败"
      message="没有拿到项目主数据和汇总信息，请检查后端服务后重试。"
      @retry="load"
    />

    <NSpin
      v-else
      :show="loading"
      class="flex min-h-0 flex-1 flex-col"
      content-class="flex min-h-0 flex-1 flex-col"
    >
      <div class="flex min-h-0 flex-1 flex-col gap-3.5">
        <section v-if="summaries.length" class="project-pulse card shrink-0">
          <div class="project-pulse__copy">
            <span class="project-pulse__eyebrow text-12px font-600 tracking-wide">
              <SvgIcon icon="mdi:briefcase-variant-outline" />
              项目组合 · {{ scopeLabel }}
            </span>
            <h1 class="text-26px leading-tight font-700 tracking-tight max-sm:text-24px">{{ overviewTitle }}</h1>
            <p class="text-12px leading-relaxed">{{ overviewDescription }}</p>

            <div class="project-pulse__signals">
              <NTag v-if="portfolio.overdue" size="small" type="error" round :bordered="false">
                <template #icon><SvgIcon icon="mdi:alert-circle-outline" /></template>
                {{ portfolio.overdue }} 条超期
              </NTag>
              <NTag v-else-if="portfolio.total" size="small" type="success" round :bordered="false">
                <template #icon><SvgIcon icon="mdi:check-circle-outline" /></template>
                没有超期
              </NTag>
              <NTag v-if="portfolio.stale" size="small" type="warning" round :bordered="false">
                <template #icon><SvgIcon icon="mdi:clock-alert-outline" /></template>
                {{ portfolio.stale }} 条停滞
              </NTag>
              <NTag v-else-if="portfolio.total" size="small" type="success" round :bordered="false">
                <template #icon><SvgIcon icon="mdi:check-circle-outline" /></template>
                没有停滞
              </NTag>
            </div>
          </div>

          <div class="project-pulse__metrics" aria-label="项目组合统计">
            <NStatistic
              class="project-pulse__metric"
              label="全部记录"
              :value="portfolio.total"
              tabular-nums
            />
            <NStatistic
              class="project-pulse__metric"
              label="未闭环"
              :value="portfolio.open"
              tabular-nums
            />
            <NStatistic
              class="project-pulse__metric"
              label="超期"
              :value="portfolio.overdue"
              tabular-nums
            />
            <NStatistic
              class="project-pulse__metric"
              label="停滞"
              :value="portfolio.stale"
              tabular-nums
            />
          </div>
        </section>

        <section
          v-if="summaries.length"
          class="flex flex-col gap-3"
          :class="{ 'min-h-0 flex-1': viewMode === 'table' }"
        >
          <div class="card flex shrink-0 flex-wrap items-center gap-2.5 px-3.5 py-3 shadow-sm">
            <div class="flex min-w-0 flex-1 flex-wrap items-center gap-2.5 max-sm:w-full">
              <NInput
                v-model:value="keyword"
                class="!w-320px"
                size="small"
                clearable
                placeholder="搜索项目、描述、负责人或部门"
              >
                <template #prefix><SvgIcon icon="mdi:magnify" /></template>
              </NInput>

              <NCheckbox v-model:checked="attentionOnly">
                仅看风险
                <span v-if="riskCount" class="ml-3px text-11px text-muted">{{ riskCount }}</span>
              </NCheckbox>

              <span class="inline-flex items-center gap-1 whitespace-nowrap text-12px text-muted max-sm:hidden">
                <SvgIcon icon="mdi:sort-variant" />
                风险优先
              </span>
              <NButton size="small" secondary :disabled="!canReset" @click="resetFilters">
                <template #icon><SvgIcon icon="mdi:backup-restore" /></template>
                重置
              </NButton>
            </div>

            <div class="ml-auto flex flex-wrap items-center gap-2.5 max-sm:ml-0 max-sm:w-full max-sm:justify-end">
              <NRadioGroup v-model:value="viewMode" class="project-view-switch" size="small" aria-label="项目视图">
                <NRadioButton value="cards">
                  <span class="project-view-switch__label">
                    <SvgIcon icon="mdi:view-grid-outline" />
                    卡片
                  </span>
                </NRadioButton>
                <NRadioButton value="table">
                  <span class="project-view-switch__label">
                    <SvgIcon icon="mdi:view-list-outline" />
                    紧凑
                  </span>
                </NRadioButton>
              </NRadioGroup>
              <NButton v-if="canAdd" type="primary" size="small" @click="openCreate">
                <template #icon><SvgIcon icon="mdi:plus" /></template>
                新建项目
              </NButton>
            </div>
          </div>

          <div v-if="visible.length && viewMode === 'cards'" class="project-grid">
            <ProjectCard
              v-for="summary in visible"
              :key="summary.project_id || 'unassigned'"
              :summary="summary"
              :project="projectOf(summary)"
              :can-edit="canEdit"
              :can-remove="canRemove"
              @edit="openEdit(summary)"
              @toggle-status="toggleProjectStatus(summary)"
              @remove="remove(summary)"
            />
          </div>

          <ProjectCompactTable
            v-else-if="visible.length"
            :summaries="visible"
            :projects="projects"
            :can-edit="canEdit"
            :can-remove="canRemove"
            @edit="openEdit"
            @toggle-status="toggleProjectStatus"
            @remove="remove"
          />

          <div v-else class="project-empty card flex-1">
            <span class="project-empty__icon">
              <SvgIcon :icon="hasRefinements ? 'mdi:filter-remove-outline' : 'mdi:folder-plus-outline'" />
            </span>
            <div>
              <h3 class="text-14px font-600">{{ emptyState.title }}</h3>
              <p class="text-12px leading-18px">{{ emptyState.hint }}</p>
            </div>
            <NButton v-if="canReset" size="small" secondary @click="resetFilters">清除筛选</NButton>
            <NButton v-else-if="canAdd" type="primary" @click="openCreate">新建第一个项目</NButton>
          </div>
        </section>

        <section v-else-if="!loading" class="project-empty project-empty--first card flex-1">
          <div class="project-empty__visual" aria-hidden="true">
            <span class="project-empty__halo"></span>
            <span class="project-empty__mark">
              <SvgIcon icon="mdi:folder-plus-outline" />
            </span>
            <span class="project-empty__float project-empty__float--records">
              <SvgIcon icon="mdi:format-list-checks" />
              记录归口
            </span>
            <span class="project-empty__float project-empty__float--risk">
              <SvgIcon icon="mdi:chart-timeline-variant" />
              风险汇总
            </span>
            <span class="project-empty__float project-empty__float--progress">
              <SvgIcon icon="mdi:check-circle-outline" />
              进度可视
            </span>
          </div>

          <div class="project-empty__copy">
            <span class="project-empty__eyebrow">
              <SvgIcon icon="mdi:briefcase-variant-outline" />
              项目组合 · 从归口开始
            </span>
            <h2>建立第一个项目</h2>
            <p class="project-empty__lead">
              把零散记录归到项目里，未闭环、超期和停滞情况会集中显示在这里，后续跟进会更有条理。
            </p>

            <ol class="project-empty__steps">
              <li>
                <span>01</span>
                <div>
                  <strong>建立项目</strong>
                  <small>确定负责人和所属部门</small>
                </div>
              </li>
              <li>
                <span>02</span>
                <div>
                  <strong>归入记录</strong>
                  <small>在台账为记录选择项目</small>
                </div>
              </li>
              <li>
                <span>03</span>
                <div>
                  <strong>查看组合</strong>
                  <small>集中识别超期与停滞</small>
                </div>
              </li>
            </ol>

            <div class="project-empty__actions">
              <NButton v-if="canAdd" type="primary" @click="openCreate">
                <template #icon><SvgIcon icon="mdi:plus" /></template>
                新建第一个项目
              </NButton>
              <span class="project-empty__note">
                {{
                  canAdd
                    ? '已有记录也可以先在台账中归入项目。'
                    : '当前账号暂无新建项目权限，请联系管理员。'
                }}
              </span>
            </div>
          </div>
        </section>
      </div>
    </NSpin>

    <ProjectFormDialog v-model:visible="formVisible" :project="editing" @saved="handleSaved" />
  </div>
</template>

<style src="@/styles/pages/ledger/projects.css"></style>
