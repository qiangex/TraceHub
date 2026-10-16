<script setup lang="ts">
import { computed, onMounted, ref } from 'vue';
import { useBoolean, useLoading } from '@sa/hooks';
import { deleteProject, fetchProjectSummary, fetchProjects } from '@/service/api';
import { useMetaStore } from '@/store/modules/meta';
import ProjectFormDialog from './modules/project-form-dialog.vue';

/**
 * 项目管理：一行一个项目。
 *
 * 只保留「未闭环」和「超期」两个数字——它们决定要不要现在处理这个项目，
 * 已完成的量级去记录台账里查就够了。
 */
const metaStore = useMetaStore();
const { loading, startLoading, endLoading } = useLoading();
const { bool: formVisible, setTrue: openForm } = useBoolean();

const summaries = ref<Api.Project.Summary[]>([]);
const projects = ref<Api.Project.ListItem[]>([]);
const editing = ref<Api.Project.ListItem | null>(null);

/** 未闭环 = 总数 - 已完成 - 不做 */
function openCount(summary: Api.Project.Summary) {
  return summary.total - summary.done - summary.wont_do;
}

const metrics = computed(() => {
  const open = summaries.value.reduce((sum, entry) => sum + openCount(entry), 0);
  const overdue = summaries.value.reduce((sum, entry) => sum + entry.overdue, 0);

  return [
    { label: '项目数', value: summaries.value.length, tone: 'primary' as const },
    { label: '未闭环记录', value: open, tone: 'primary' as const },
    { label: '已超期', value: overdue, tone: 'danger' as const }
  ];
});

/** 概览数字跟着语义色走，超期那项才显红 */
function metricTone(tone: 'primary' | 'danger') {
  return tone === 'danger' ? 'text-danger' : 'text-ink';
}

function ownerName(projectId: number) {
  return projects.value.find(entry => entry.id === projectId)?.owner?.display_name ?? '-';
}

async function load() {
  startLoading();
  try {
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
  const project = projects.value.find(entry => entry.id === summary.project_id);

  if (!project) return;

  editing.value = project;
  openForm();
}

/** 项目改完，下拉选项和汇总都得跟着更新。 */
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
  <div class="flex flex-col">
    <PageHeader>
      <template #left>
        <div class="flex flex-wrap items-center gap-x-14px gap-y-6px text-12px text-muted">
          <span v-for="metric in metrics" :key="metric.label" class="flex items-baseline gap-5px">
            <span class="text-15px font-600 tabular-nums" :class="metricTone(metric.tone)">{{ metric.value }}</span>
            {{ metric.label }}
          </span>
        </div>
      </template>
      <template #actions>
        <NButton type="primary" @click="openCreate">
          <template #icon><SvgIcon icon="mdi:plus" /></template>
          新建项目
        </NButton>
      </template>
    </PageHeader>

    <NSpin :show="loading">
      <p
        v-if="!summaries.length && !loading"
        class="m-0 rd-10px border border-dashed border-line py-80px text-center text-14px text-muted"
      >
        还没有项目，先建一个
      </p>

      <!-- 列宽固定，窄屏在卡片内横向滚（和台账的表格一个用法），不把整页撑出横向滚动 -->
      <div v-else class="card overflow-x-auto">
        <div class="min-w-560px">
          <div
            class="th-project-grid items-center gap-16px border-b border-line bg-sunken px-20px py-10px text-12px font-600 text-ink-soft"
          >
            <span>项目</span>
            <span class="text-right">未闭环</span>
            <span class="text-right">已超期</span>
            <span>负责人</span>
            <span class="text-right">操作</span>
          </div>

          <div
            v-for="summary in summaries"
            :key="summary.project_id ?? summary.name"
            class="th-project-grid items-center gap-16px border-b border-line px-20px py-14px transition-colors last:border-b-0 hover:bg-sunken"
          >
            <div class="min-w-0">
              <RouterLink
                v-if="summary.project_id"
                class="text-14px font-500 text-ink transition-colors hover:text-primary"
                :to="{ name: 'records_ledger', query: { project_id: summary.project_id } }"
              >
                {{ summary.name }}
              </RouterLink>
              <span v-else class="text-14px font-500 text-ink">{{ summary.name }}</span>
              <div class="mt-4px flex flex-wrap items-center gap-8px text-12px text-muted">
                <span v-if="summary.project_id">共 {{ summary.total }} 条</span>
                <span v-if="summary.stale" class="text-warn">停滞 {{ summary.stale }}</span>
              </div>
            </div>

            <div class="text-right text-14px font-600 tabular-nums text-ink">{{ openCount(summary) }}</div>
            <div
              class="text-right text-14px tabular-nums"
              :class="summary.overdue ? 'font-600 text-danger' : 'text-muted'"
            >
              {{ summary.overdue || '-' }}
            </div>
            <div class="truncate text-12px text-muted">{{ ownerName(summary.project_id) }}</div>

            <div class="flex justify-end gap-4px">
              <template v-if="summary.project_id">
                <NButton size="small" quaternary title="编辑" @click="openEdit(summary)">
                  <template #icon><SvgIcon icon="mdi:pencil-outline" /></template>
                </NButton>
                <NButton size="small" quaternary type="error" title="删除" @click="remove(summary)">
                  <template #icon><SvgIcon icon="mdi:trash-can-outline" /></template>
                </NButton>
              </template>
              <span v-else class="text-12px text-muted">未归类</span>
            </div>
          </div>
        </div>
      </div>
    </NSpin>

    <ProjectFormDialog v-model:visible="formVisible" :project="editing" @saved="handleSaved" />
  </div>
</template>

<style scoped>
/* 表头和数据行共用一套列宽，避免两边各写一遍对不齐 */
.th-project-grid {
  display: grid;
  grid-template-columns: minmax(200px, 2fr) 96px 96px minmax(90px, 1fr) 88px;
}
</style>
