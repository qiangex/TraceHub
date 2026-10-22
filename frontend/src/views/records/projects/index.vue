<script setup lang="ts">
import { computed, onMounted, ref } from 'vue';
import { useBoolean, useLoading } from '@sa/hooks';
import { deleteProject, fetchProjectSummary, fetchProjects } from '@/service/api';
import { useMetaStore } from '@/store/modules/meta';
import ProjectFormDialog from './modules/project-form-dialog.vue';
import ProjectPulseCard from './modules/project-pulse-card.vue';
import ProjectPulsePanel from './modules/project-pulse-panel.vue';
import { RISK_META, openCount, riskOf } from './modules/project-metrics';

/**
 * 项目管理：一块总览面板 + 一面项目卡墙。
 * 要看的是"哪个项目现在有麻烦"而不是字段对齐，所以用卡片而不是表格，按风险从高到低排。
 */
const metaStore = useMetaStore();
const { loading, startLoading, endLoading } = useLoading();
const { bool: formVisible, setTrue: openForm } = useBoolean();

const summaries = ref<Api.Project.Summary[]>([]);
const projects = ref<Api.Project.ListItem[]>([]);
const editing = ref<Api.Project.ListItem | null>(null);
const view = ref<'all' | 'watch'>('all');

const projectMap = computed(() => new Map(projects.value.map(project => [project.id, project])));

/** 未归类是后端造的桶（project_id = 0），不在项目字典里，所以查不到。 */
function projectOf(summary: Api.Project.Summary) {
  return projectMap.value.get(summary.project_id) ?? null;
}

function needsAttention(summary: Api.Project.Summary) {
  const risk = riskOf(summary);
  return risk === 'danger' || risk === 'warn';
}

const watchCount = computed(() => summaries.value.filter(needsAttention).length);

/** 有麻烦的排前面，风险同级时看未闭环量；未归类沉到最后一格。 */
function compare(a: Api.Project.Summary, b: Api.Project.Summary) {
  if (!a.project_id !== !b.project_id) return a.project_id ? -1 : 1;

  const rank = RISK_META[riskOf(b)].rank - RISK_META[riskOf(a)].rank;
  if (rank) return rank;

  return openCount(b) - openCount(a) || a.name.localeCompare(b.name, 'zh-Hans-CN');
}

const visible = computed(() => {
  const list = view.value === 'watch' ? summaries.value.filter(needsAttention) : summaries.value;
  return [...list].sort(compare);
});

async function load() {
  startLoading();
  try {
    await metaStore.load();
    const [summaryRes, projectRes] = await Promise.all([fetchProjectSummary(), fetchProjects()]);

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

function remove(summary: Api.Project.Summary) {
  window.$dialog?.warning({
    title: '删除项目',
    content: `确认删除项目「${summary.name}」？项目下的记录不会被删除，只会变成"未归类"。`,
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

onMounted(load);
</script>

<template>
  <div class="th-page flex flex-col">
    <PageHeader>
      <template #left>
        <NRadioGroup v-model:value="view" size="small">
          <NRadioButton value="all">全部项目</NRadioButton>
          <NRadioButton value="watch">需关注{{ watchCount ? ` ${watchCount}` : '' }}</NRadioButton>
        </NRadioGroup>
        <span class="text-12px text-muted">
          {{ visible.length }} / {{ summaries.length }} 个项目
        </span>
      </template>
      <template #actions>
        <NButton type="primary" @click="openCreate">
          <template #icon><SvgIcon icon="mdi:plus" /></template>
          新建项目
        </NButton>
      </template>
    </PageHeader>

    <NSpin :show="loading">
      <ProjectPulsePanel v-if="summaries.length" :summaries="summaries" />

      <div v-if="visible.length" class="th-wall" :class="{ 'mt-14px': summaries.length }">
        <ProjectPulseCard
          v-for="(summary, index) in visible"
          :key="summary.project_id || 'unassigned'"
          :summary="summary"
          :project="projectOf(summary)"
          :index="index"
          @edit="openEdit(summary)"
          @remove="remove(summary)"
        />
      </div>

      <p
        v-else-if="summaries.length"
        class="m-0 mt-14px rd-12px border border-dashed border-line py-48px text-center text-13px text-muted"
      >
        没有需要关注的项目，可以先歇一会儿。
      </p>

      <section
        v-else-if="!loading"
        class="flex flex-col items-center gap-10px rd-12px border border-dashed border-line-strong bg-sunken px-24px py-52px text-center"
      >
        <span class="grid h-56px w-56px place-items-center rd-16px border border-dashed border-line-strong text-26px text-muted">
          <SvgIcon icon="mdi:folder-plus-outline" />
        </span>
        <h3 class="m-0 text-16px font-600 text-ink">还没有项目</h3>
        <p class="m-0 max-w-380px text-13px leading-relaxed text-muted">
          项目把同一条线索下的记录归到一起。建好之后，每个项目剩多少未闭环、有没有超期，都会实时反映在这面墙上。
        </p>
        <NButton class="mt-6px" type="primary" @click="openCreate">新建第一个项目</NButton>
      </section>
    </NSpin>

    <ProjectFormDialog v-model:visible="formVisible" :project="editing" @saved="handleSaved" />
  </div>
</template>

<!-- 本页专用配色见 modules/project-theme.css，不进全局令牌表 -->
<style src="./modules/project-theme.css"></style>

<style scoped>
/* min() 兜住极窄屏：容器比 300px 还小时按容器宽度排一列，不会撑出横向滚动 */
.th-wall {
  display: grid;
  gap: 18px;
  grid-template-columns: repeat(auto-fill, minmax(min(300px, 100%), 1fr));
}
</style>
