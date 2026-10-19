<script setup lang="ts">
import { computed, h, onMounted, reactive, ref, watch } from 'vue';
import { RouterLink } from 'vue-router';
import { NButton } from 'naive-ui';
import dayjs from 'dayjs';
import { useLoading } from '@sa/hooks';
import {
  createWorklog,
  deleteWorklog,
  exportWorklogs,
  fetchItemList,
  fetchWorklogs,
  fetchWorklogSummary,
  updateWorklog
} from '@/service/api';
import { useAuthStore } from '@/store/modules/auth';
import { useMetaStore } from '@/store/modules/meta';
import { downloadBlob } from '@/utils/common';

const authStore = useAuthStore();
const metaStore = useMetaStore();
const { loading, startLoading, endLoading } = useLoading();

const currentUserId = Number(authStore.userInfo.userId) || null;
const currentMonth = dayjs().format('YYYY-MM');

const monthOptions = computed(() => {
  const options = Array.from({ length: 12 }, (_, index) => {
    const value = dayjs().subtract(index, 'month').format('YYYY-MM');
    return { label: dayjs(value).format('YYYY 年 M 月'), value };
  });

  return [...options, { label: '全部时间', value: '__all__' }];
});

const month = ref(currentMonth);
const projectId = ref<number | null>(null);
const userId = ref<number | null>(currentUserId);
const summary = ref<Api.Worklog.Summary | null>(null);
const rows = ref<Api.Worklog.Item[]>([]);
const total = ref(0);
const page = ref(1);
const pageSize = 20;

const filters = computed<Api.Worklog.Filters>(() => ({
  month: month.value === '__all__' ? null : month.value,
  project_id: projectId.value,
  user_id: userId.value
}));

const periodLabel = computed(() => (month.value === '__all__' ? '全部时间' : dayjs(month.value).format('YYYY 年 M 月')));
const selectedUserLabel = computed(() => {
  if (userId.value === currentUserId) return '我的工时';
  if (userId.value == null) return '全部成员';

  return metaStore.userOptions.find(option => option.value === userId.value)?.label ?? '指定成员';
});
const selectedProjectLabel = computed(
  () => metaStore.projectOptions.find(option => option.value === projectId.value)?.label ?? '全部项目'
);
const canReset = computed(
  () => month.value !== currentMonth || projectId.value !== null || userId.value !== currentUserId
);
const overviewTitle = computed(() => {
  if (userId.value === currentUserId) return '我的工时投入';
  if (userId.value == null) return '团队工时投入';

  return `${selectedUserLabel.value}的工时投入`;
});
const totalDaysLabel = computed(() =>
  Number(summary.value?.total_days ?? 0).toLocaleString('zh-CN', { maximumFractionDigits: 2 })
);

const projectRows = computed(() => summary.value?.by_project ?? []);
const maxProjectDays = computed(() => Math.max(...projectRows.value.map(row => row.days), 1));
const scrollX = computed(() => (authStore.isAdmin ? 1040 : 900));
const PROJECT_COLORS = [
  'var(--worklog-project-1)',
  'var(--worklog-project-2)',
  'var(--worklog-project-3)',
  'var(--worklog-project-4)',
  'var(--worklog-project-5)'
] as const;

function projectWidth(days: number) {
  return `${Math.max((days / maxProjectDays.value) * 100, 4)}%`;
}

function projectColor(index: number) {
  return PROJECT_COLORS[index % PROJECT_COLORS.length];
}

const tableThemeOverrides = { borderColor: 'var(--th-line)' };

const columns = computed<NaiveUI.TableColumn<Api.Worklog.Item>[]>(() => [
  {
    title: '序号',
    key: 'index',
    width: 64,
    align: 'center',
    titleAlign: 'center',
    fixed: 'left',
    render: (_row, index) =>
      h('span', { class: 'text-12px tabular-nums text-muted' }, index + 1 + (page.value - 1) * pageSize)
  },
  { title: '报工日期', key: 'work_date', width: 110, align: 'center', titleAlign: 'center' },
  {
    title: '工作内容',
    key: 'content',
    minWidth: 260,
    ellipsis: { tooltip: true },
    align: 'left',
    titleAlign: 'center',
    render: row =>
      h('div', { class: 'min-w-0' }, [
        row.item_id
          ? h(RouterLink, { to: { name: 'item', params: { id: row.item_id } }, class: 'block truncate text-13px' }, () =>
              row.content
            )
          : h('span', { class: 'block truncate text-13px text-ink-soft' }, row.content),
        row.item_code ? h('span', { class: 'mt-1px block text-11px text-muted' }, row.item_code) : null
      ])
  },
  ...(authStore.isAdmin
    ? [
        {
          title: '报工人',
          key: 'user_name',
          width: 100,
          align: 'center' as const,
          titleAlign: 'center' as const,
          render: (row: Api.Worklog.Item) => row.user?.display_name ?? '未指派'
        }
      ]
    : []),
  {
    title: '项目',
    key: 'project_name',
    width: 120,
    align: 'center',
    titleAlign: 'center',
    render: row => row.project_name || h('span', { class: 'text-muted' }, '未归类')
  },
  {
    title: '人天',
    key: 'days',
    width: 80,
    align: 'center',
    titleAlign: 'center',
    render: row => h('span', { class: 'font-600 tabular-nums' }, String(row.days))
  },
  {
    title: '说明',
    key: 'note',
    minWidth: 180,
    ellipsis: { tooltip: true },
    align: 'left',
    titleAlign: 'center',
    render: row => row.note || h('span', { class: 'text-muted' }, '-')
  },
  ...(authStore.canWrite
    ? [
        {
          title: '操作',
          key: 'actions',
          width: 110,
          align: 'center' as const,
          titleAlign: 'center' as const,
          fixed: 'right' as const,
          render: (row: Api.Worklog.Item) =>
            h('div', { class: 'flex justify-center gap-4px' }, [
              h(NButton, { size: 'tiny', quaternary: true, onClick: () => openEdit(row) }, () => '修改'),
              h(NButton, { size: 'tiny', quaternary: true, type: 'error', onClick: () => remove(row) }, () => '删除')
            ])
        }
      ]
    : [])
]);

function rowKey(row: Api.Worklog.Item) {
  return row.id;
}

async function load() {
  startLoading();
  try {
    const [summaryRes, listRes] = await Promise.all([
      fetchWorklogSummary(filters.value),
      fetchWorklogs({ ...filters.value, page: page.value, pageSize })
    ]);

    summary.value = summaryRes.data;
    rows.value = listRes.data?.items ?? [];
    total.value = listRes.data?.total ?? 0;
  } finally {
    endLoading();
  }
}

async function exportCsv() {
  const { blob, filename } = await exportWorklogs(filters.value);
  if (!blob || !filename) {
    window.$message?.error('导出失败');
    return;
  }
  downloadBlob(blob, filename);
}

function resetFilters() {
  month.value = currentMonth;
  projectId.value = null;
  userId.value = currentUserId;
}

const dialogVisible = ref(false);
const editingId = ref<number | null>(null);
const submitting = ref(false);
const itemOptions = ref<Array<{ label: string; value: number; title: string; projectId: number | null }>>([]);

const form = reactive({
  item_id: null as number | null,
  content: '',
  project_id: null as number | null,
  work_date: dayjs().format('YYYY-MM-DD'),
  days: 1,
  kind: 'actual' as Api.Worklog.Kind,
  note: '',
  user_id: null as number | null
});

function openCreate() {
  editingId.value = null;
  Object.assign(form, {
    item_id: null,
    content: '',
    project_id: null,
    work_date: dayjs().format('YYYY-MM-DD'),
    days: 1,
    kind: 'actual',
    note: '',
    user_id: null
  });
  dialogVisible.value = true;
}

function openEdit(row: Api.Worklog.Item) {
  editingId.value = row.id;
  Object.assign(form, {
    item_id: row.item_id,
    content: row.content,
    project_id: row.project_id ?? null,
    work_date: row.work_date,
    days: row.days,
    kind: row.kind,
    note: row.note ?? '',
    user_id: row.user?.id ?? null
  });
  itemOptions.value = row.item_id
    ? [
        {
          label: `${row.item_code} ${row.item_title}`,
          value: row.item_id,
          title: row.item_title,
          projectId: row.project_id ?? null
        }
      ]
    : [];
  dialogVisible.value = true;
}

async function searchItems(keyword: string) {
  const { data } = await fetchItemList({ q: keyword, pageSize: 20 });
  itemOptions.value = (data?.items ?? []).map(item => ({
    label: `${item.code} ${item.title}`,
    value: item.id,
    title: item.title,
    projectId: item.project?.id ?? null
  }));
}

function selectItem(itemId: number | null) {
  const item = itemOptions.value.find(option => option.value === itemId);
  if (!item) return;

  form.content = item.title;
  form.project_id = item.projectId;
}

async function save() {
  if (!form.content.trim()) return;

  submitting.value = true;
  try {
    const payload = {
      item_id: form.item_id,
      content: form.content.trim(),
      project_id: form.project_id,
      work_date: form.work_date,
      days: Number(form.days),
      kind: form.kind,
      note: form.note || null,
      user_id: form.user_id
    };

    const { error } = editingId.value ? await updateWorklog(editingId.value, payload) : await createWorklog(payload);
    if (error) return;

    window.$message?.success(editingId.value ? '已更新报工' : '已记一笔工时');
    dialogVisible.value = false;
    await load();
  } finally {
    submitting.value = false;
  }
}

function submit() {
  if (!form.content.trim()) {
    window.$message?.warning('请填写工作内容');
    return;
  }

  if (!editingId.value) {
    void save();
    return;
  }

  window.$dialog?.warning({
    title: '确认保存修改',
    content: `确认把 ${form.work_date} 的报工修改为 ${form.days} 人天？`,
    positiveText: '确认保存',
    negativeText: '取消',
    onPositiveClick: async () => {
      await save();
    }
  });
}

function remove(row: Api.Worklog.Item) {
  window.$dialog?.warning({
    title: '删除报工',
    content: `确认删除 ${row.work_date} 的 ${row.days} 人天？`,
    positiveText: '删除',
    negativeText: '取消',
    onPositiveClick: async () => {
      const { error } = await deleteWorklog(row.id);
      if (error) return;

      window.$message?.success('已删除');
      await load();
    }
  });
}

watch([month, projectId, userId], () => {
  page.value = 1;
});

watch([month, projectId, userId, page], load, { immediate: true });

onMounted(() => {
  metaStore.load();
});
</script>

<template>
  <div class="worklog-page flex min-w-0 flex-1 flex-col">
    <div class="card flex min-h-0 min-w-0 flex-1 flex-col overflow-hidden">
      <div class="flex shrink-0 flex-wrap items-center gap-8px px-16px pt-14px max-sm:px-12px">
        <div class="flex min-w-0 flex-1 flex-wrap items-center gap-8px">
          <NSelect
            v-model:value="month"
            class="w-168px max-sm:w-[calc(50%-4px)]"
            size="small"
            :options="monthOptions"
            aria-label="月份"
          />
          <NSelect
            v-model:value="projectId"
            class="w-190px max-sm:w-[calc(50%-4px)]"
            size="small"
            :options="metaStore.projectOptions"
            placeholder="全部项目"
            clearable
            filterable
            aria-label="项目"
          />
          <NSelect
            v-if="authStore.isAdmin"
            v-model:value="userId"
            class="w-160px max-sm:w-[calc(50%-4px)]"
            size="small"
            :options="metaStore.userOptions"
            placeholder="全部成员"
            clearable
            filterable
            aria-label="成员"
          />
          <NButton size="small" quaternary :disabled="!canReset" @click="resetFilters">
            <template #icon><SvgIcon icon="mdi:backup-restore" /></template>
            重置
          </NButton>
        </div>

        <div class="ml-auto flex items-center gap-8px max-sm:ml-0 max-sm:w-full max-sm:justify-end">
          <NButton size="small" :disabled="!total" @click="exportCsv">
            <template #icon><SvgIcon icon="mdi:download-outline" /></template>
            导出 CSV
          </NButton>
          <NButton v-if="authStore.canWrite" size="small" type="primary" @click="openCreate">
            <template #icon><SvgIcon icon="mdi:plus" /></template>
            记一笔工时
          </NButton>
        </div>
      </div>

      <section class="worklog-overview relative mx-16px mt-14px shrink-0 overflow-hidden max-sm:mx-12px">
        <div class="worklog-overview__content">
          <div class="worklog-period-chip">
            <SvgIcon icon="mdi:calendar-month-outline" />
            <span>{{ periodLabel }}</span>
            <span class="worklog-period-chip__dot" />
            <span>{{ selectedProjectLabel }}</span>
          </div>

          <p class="mt-14px mb-0 text-12px font-500 text-[var(--worklog-muted)]">{{ overviewTitle }}</p>
          <div class="mt-4px flex items-end gap-7px">
            <span class="worklog-total-value tabular-nums">
              {{ totalDaysLabel }}
            </span>
            <span class="mb-4px text-13px font-500 text-[var(--worklog-muted)]">人天</span>
          </div>

          <div class="worklog-stats mt-18px">
            <div>
              <strong>{{ summary?.total_count ?? 0 }}</strong>
              <span>笔报工</span>
            </div>
            <i />
            <div>
              <strong>{{ summary?.item_count ?? 0 }}</strong>
              <span>个工作项</span>
            </div>
            <i />
            <div>
              <strong>{{ projectRows.length }}</strong>
              <span>个项目</span>
            </div>
          </div>
        </div>

        <div class="worklog-projects">
          <div class="flex items-baseline gap-8px">
            <h3 class="m-0 text-13px font-600 text-[var(--worklog-ink)]">项目投入</h3>
            <span class="text-11px text-[var(--worklog-muted)]">{{ selectedUserLabel }}</span>
          </div>

          <p v-if="!projectRows.length" class="mt-18px mb-0 text-12px text-[var(--worklog-muted)]">
            当前区间还没有归入项目的工时
          </p>
          <div v-else class="worklog-project-scroll mt-13px space-y-11px">
            <div v-for="(row, index) in projectRows" :key="row.key || row.label">
              <div class="flex items-center gap-7px text-11px">
                <span class="h-7px w-7px shrink-0 rd-full" :style="{ background: projectColor(index) }" />
                <span class="min-w-0 flex-1 truncate font-500 text-[var(--worklog-ink-soft)]">{{ row.label }}</span>
                <span class="shrink-0 text-[var(--worklog-muted)]">{{ row.count }} 笔</span>
                <span class="w-48px shrink-0 text-right font-600 tabular-nums text-[var(--worklog-ink)]">
                  {{ row.days }}
                </span>
              </div>
              <div class="worklog-project-track mt-5px">
                <div
                  class="h-full rd-full"
                  :style="{ width: projectWidth(row.days), background: projectColor(index) }"
                />
              </div>
            </div>
          </div>
        </div>
      </section>

      <div class="flex min-h-0 flex-1 flex-col px-16px pb-16px pt-14px max-sm:px-12px">
        <div class="mb-9px flex shrink-0 items-baseline gap-8px">
          <h2 class="m-0 text-13px font-600 text-ink">工时明细</h2>
          <span class="text-11px text-muted">共 {{ total }} 笔</span>
          <span class="ml-auto hidden text-11px text-muted sm:inline">
            工时单位为人天，支持 0.5 半日
          </span>
        </div>

        <div class="min-h-240px flex-1 overflow-hidden rd-10px border border-line">
          <NDataTable
            remote
            flex-height
            size="small"
            class="h-full"
            :bordered="false"
            :single-line="false"
            :data="rows"
            :loading="loading"
            :scroll-x="scrollX"
            :pagination="false"
            :row-key="rowKey"
            :columns="columns"
            :theme-overrides="tableThemeOverrides"
          >
            <template #empty>
              <p class="m-0 py-16px text-center text-12px text-muted">本区间还没有报工</p>
            </template>
          </NDataTable>
        </div>

        <footer class="mt-12px flex flex-wrap items-center gap-10px">
          <span class="text-12px text-muted">共 {{ total }} 笔报工</span>
          <NPagination
            v-if="total"
            v-model:page="page"
            class="ml-auto"
            :page-size="pageSize"
            :item-count="total"
            :page-slot="5"
          />
        </footer>
      </div>
    </div>

    <NModal
      v-model:show="dialogVisible"
      preset="card"
      content-scrollable
      :title="editingId ? '修改报工' : '记一笔工时'"
      style="width: min(520px, calc(100vw - 32px)); max-height: calc(100vh - 32px)"
    >
      <div class="flex flex-col gap-14px">
        <div>
          <label class="field-label">工作内容</label>
          <NInput
            v-model:value="form.content"
            maxlength="255"
            show-count
            placeholder="例如：档案借阅接口联调"
          />
        </div>

        <div>
          <label class="field-label">关联记录（可选）</label>
          <NSelect
            v-model:value="form.item_id"
            filterable
            remote
            clearable
            :options="itemOptions"
            :disabled="!!editingId"
            placeholder="需要时再搜索关联记录"
            @search="searchItems"
            @update:value="selectItem"
          />
          <p class="mt-4px mb-0 text-11px leading-relaxed text-muted">
            不关联记录也能直接统计；选择后会带出台账中的工作内容和项目。
          </p>
        </div>

        <div>
          <label class="field-label">项目（可选）</label>
          <NSelect
            v-model:value="form.project_id"
            clearable
            filterable
            :options="metaStore.projectOptions"
            placeholder="未归类"
          />
        </div>

        <div>
          <label class="field-label">报工日期</label>
          <NDatePicker v-model:formatted-value="form.work_date" class="w-full" value-format="yyyy-MM-dd" type="date" />
        </div>

        <div>
          <label class="field-label">人天</label>
          <NInputNumber v-model:value="form.days" class="w-full" :min="0.5" :step="0.5" :precision="1" />
        </div>

        <div v-if="authStore.isAdmin">
          <label class="field-label">报工人</label>
          <NSelect
            v-model:value="form.user_id"
            clearable
            :options="metaStore.userOptions"
            placeholder="默认记在自己头上"
          />
        </div>

        <div>
          <label class="field-label">类别</label>
          <NSelect
            v-model:value="form.kind"
            :options="[
              { label: '实际报工', value: 'actual' },
              { label: '事后调整', value: 'adjust' }
            ]"
          />
        </div>

        <div>
          <label class="field-label">说明</label>
          <NInput v-model:value="form.note" type="textarea" :rows="3" placeholder="补充说明（可选）" />
        </div>
      </div>

      <template #footer>
        <div class="flex justify-end gap-8px">
          <NButton @click="dialogVisible = false">取消</NButton>
          <NButton type="primary" :loading="submitting" @click="submit">保存</NButton>
        </div>
      </template>
    </NModal>
  </div>
</template>

<style scoped>
.worklog-page {
  --worklog-ink: #10213a;
  --worklog-ink-soft: #36465d;
  --worklog-muted: #708097;
  --worklog-hero-bg: linear-gradient(125deg, #edf5ff 0%, #f8fbff 54%, #eefaf7 100%);
  --worklog-hero-border: rgb(46 107 196 / 0.14);
  --worklog-hero-glow: rgb(37 99 235 / 0.12);
  --worklog-track: rgb(30 64 112 / 0.09);
  --worklog-chip: rgb(255 255 255 / 0.7);
  --worklog-project-1: #2563eb;
  --worklog-project-2: #0f9f8f;
  --worklog-project-3: #e28a14;
  --worklog-project-4: #d75d7f;
  --worklog-project-5: #64748b;
}

.dark .worklog-page {
  --worklog-ink: #edf3fb;
  --worklog-ink-soft: #c9d5e5;
  --worklog-muted: #94a3b8;
  --worklog-hero-bg: linear-gradient(125deg, #182230 0%, #1b2532 54%, #182b29 100%);
  --worklog-hero-border: rgb(255 255 255 / 0.07);
  --worklog-hero-glow: rgb(59 130 246 / 0.2);
  --worklog-track: rgb(255 255 255 / 0.1);
  --worklog-chip: rgb(255 255 255 / 0.06);
  --worklog-project-1: #60a5fa;
  --worklog-project-2: #2dd4bf;
  --worklog-project-3: #fbbf24;
  --worklog-project-4: #fb7185;
  --worklog-project-5: #94a3b8;
}

.worklog-overview {
  display: grid;
  grid-template-columns: minmax(310px, 0.9fr) minmax(360px, 1.1fr);
  min-height: 168px;
  border: 1px solid var(--worklog-hero-border);
  border-radius: 14px;
  background: var(--worklog-hero-bg);
  box-shadow: 0 1px 2px rgb(15 27 45 / 0.03), 0 18px 36px -32px rgb(15 27 45 / 0.45);
}

.worklog-overview::after {
  position: absolute;
  top: -96px;
  right: -44px;
  width: 230px;
  height: 230px;
  border-radius: 50%;
  background: radial-gradient(circle, var(--worklog-hero-glow) 0%, transparent 68%);
  content: '';
  pointer-events: none;
}

.worklog-overview__content {
  padding: 18px 24px 20px;
}

.worklog-total-value {
  color: var(--worklog-ink);
  font-size: 42px;
  font-weight: 650;
  line-height: 1;
  letter-spacing: -0.04em;
}

.worklog-period-chip {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  max-width: 100%;
  padding: 5px 10px;
  border: 1px solid var(--worklog-hero-border);
  border-radius: 999px;
  background: var(--worklog-chip);
  color: var(--worklog-muted);
  font-size: 11px;
  line-height: 1;
  backdrop-filter: blur(8px);
}

.worklog-period-chip span {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.worklog-period-chip__dot {
  flex: 0 0 auto;
  width: 3px;
  height: 3px;
  border-radius: 50%;
  background: currentColor;
  opacity: 0.6;
}

.worklog-stats {
  display: flex;
  align-items: center;
  gap: 14px;
}

.worklog-stats div {
  display: flex;
  align-items: baseline;
  gap: 5px;
  min-width: 0;
}

.worklog-stats strong {
  color: var(--worklog-ink);
  font-size: 15px;
  font-weight: 650;
  font-variant-numeric: tabular-nums;
}

.worklog-stats span {
  color: var(--worklog-muted);
  font-size: 11px;
  white-space: nowrap;
}

.worklog-stats i {
  width: 1px;
  height: 14px;
  background: var(--worklog-hero-border);
}

.worklog-projects {
  position: relative;
  min-width: 0;
  padding: 20px 24px 20px 28px;
  border-left: 1px solid var(--worklog-hero-border);
}

.worklog-projects::before {
  position: absolute;
  top: 20px;
  bottom: 20px;
  left: -1px;
  width: 1px;
  background: linear-gradient(transparent, var(--worklog-hero-border) 18%, var(--worklog-hero-border) 82%, transparent);
  content: '';
}

.worklog-project-track {
  height: 5px;
  overflow: hidden;
  border-radius: 999px;
  background: var(--worklog-track);
}

.worklog-project-scroll {
  max-height: 94px;
  padding-right: 4px;
  overflow-y: auto;
}

.worklog-project-scroll::-webkit-scrollbar {
  width: 4px;
}

.worklog-project-scroll::-webkit-scrollbar-thumb {
  border-radius: 999px;
  background: var(--worklog-track);
}

@media (max-width: 767px) {
  .worklog-overview {
    grid-template-columns: minmax(0, 1fr);
  }

  .worklog-overview__content {
    padding: 16px 18px 18px;
  }

  .worklog-projects {
    padding: 16px 18px 18px;
    border-top: 1px solid var(--worklog-hero-border);
    border-left: 0;
  }

  .worklog-projects::before {
    display: none;
  }

  .worklog-stats {
    gap: 10px;
  }

  .worklog-stats span {
    font-size: 10px;
  }
}
</style>
