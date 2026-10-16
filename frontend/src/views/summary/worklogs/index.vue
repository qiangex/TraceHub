<script setup lang="ts">
import { computed, h, onMounted, reactive, ref, watch } from 'vue';
import { RouterLink } from 'vue-router';
import dayjs from 'dayjs';
import { NButton } from 'naive-ui';
import { useLoading } from '@sa/hooks';
import { copyText, downloadBlob } from '@/utils/common';
import {
  createWorklog,
  deleteWorklog,
  exportWorklogs,
  fetchItemList,
  fetchWorklogReport,
  fetchWorklogSummary,
  fetchWorklogs,
  updateWorklog
} from '@/service/api';
import { useMetaStore } from '@/store/modules/meta';

/**
 * 工时统计：按月份把报工汇成一份能给领导看的清单。
 *
 * 单位统一是**人天**（支持 0.5 半日），这是从需求文档、问题记录、工作量评估表里统一出来的口径。
 * 左侧选范围，右侧是清单正文 + 汇总 + 明细；三块用同一组筛选条件，口径必然一致。
 */
const metaStore = useMetaStore();
const { loading, startLoading, endLoading } = useLoading();

/** 月份选项：近 12 个月 + 全部 */
const monthOptions = computed(() => {
  const options = Array.from({ length: 12 }, (_, index) => {
    const value = dayjs().subtract(index, 'month').format('YYYY-MM');
    return { label: `${dayjs(value).format('YYYY 年 M 月')}`, value };
  });

  return [...options, { label: '全部时间', value: '__all__' }];
});

const month = ref<string>(dayjs().format('YYYY-MM'));
const projectId = ref<number | null>(null);
const userId = ref<number | null>(null);
const summaryView = ref<'user' | 'project'>('user');

const summary = ref<Api.Worklog.Summary | null>(null);
const report = ref<Api.Worklog.Report | null>(null);
const rows = ref<Api.Worklog.Item[]>([]);
const total = ref(0);
const page = ref(1);
const pageSize = 20;

/** 当前筛选条件，明细 / 汇总 / 清单三处共用 */
const filters = computed<Api.Worklog.Filters>(() => ({
  month: month.value === '__all__' ? null : month.value,
  project_id: projectId.value,
  user_id: userId.value
}));

const metrics = computed(() => [
  { label: '合计人天', value: summary.value?.total_days ?? 0, tone: 'primary' as const },
  { label: '报工笔数', value: summary.value?.total_count ?? 0, tone: 'ok' as const },
  { label: '涉及记录', value: summary.value?.item_count ?? 0, tone: 'primary' as const },
  { label: '参与人数', value: summary.value?.by_user.length ?? 0, tone: 'ok' as const }
]);

const summaryRows = computed<Api.Worklog.SummaryRow[]>(() =>
  summaryView.value === 'user' ? (summary.value?.by_user ?? []) : (summary.value?.by_project ?? [])
);

const sourceOptions = [
  { label: '按人', value: 'user' as const },
  { label: '按项目', value: 'project' as const }
];

const kindOptions = [
  { label: '实际报工', value: 'actual' as const },
  { label: '事后调整', value: 'adjust' as const }
];

/**
 * 明细列定义写在脚本里（和台账一致），单元格用 render 生成。
 *
 * 不使用表格的 `#cell-xxx` 插槽：那种写法要求给 NDataTable 补齐泛型插槽类型，
 * 而这里的列本来就要渲染组件，render 更直接，也不用跟插槽类型较劲。
 */
const columns: NaiveUI.TableColumn<Api.Worklog.Item>[] = [
  { title: '报工日期', key: 'work_date', width: 110 },
  {
    title: '报工人',
    key: 'user_name',
    width: 100,
    render: row => row.user?.display_name ?? '未指派'
  },
  {
    title: '记录',
    key: 'item_title',
    ellipsis: { tooltip: true },
    render: row =>
      h(RouterLink, { to: { name: 'item', params: { id: row.item_id } }, class: 'text-13px' }, () => [
        h('span', { class: 'text-muted' }, row.item_code),
        ` ${row.item_title}`
      ])
  },
  {
    title: '人天',
    key: 'days',
    width: 80,
    align: 'right',
    render: row => h('span', { class: 'font-600 tabular-nums' }, String(row.days))
  },
  { title: '说明', key: 'note', ellipsis: { tooltip: true } },
  {
    title: '操作',
    key: 'actions',
    width: 110,
    align: 'right',
    render: row =>
      h('div', { class: 'flex justify-end gap-4px' }, [
        h(NButton, { size: 'tiny', quaternary: true, onClick: () => openEdit(row) }, () => '编辑'),
        h(
          NButton,
          { size: 'tiny', quaternary: true, type: 'error', onClick: () => remove(row) },
          () => '删除'
        )
      ])
  }
];

function rowKey(row: Api.Worklog.Item) {
  return row.id;
}

async function load() {
  startLoading();
  try {
    const [summaryRes, reportRes, listRes] = await Promise.all([
      fetchWorklogSummary(filters.value),
      fetchWorklogReport(filters.value),
      fetchWorklogs({ ...filters.value, page: page.value, pageSize })
    ]);

    summary.value = summaryRes.data;
    report.value = reportRes.data;
    rows.value = listRes.data?.items ?? [];
    total.value = listRes.data?.total ?? 0;
  } finally {
    endLoading();
  }
}

async function copyReport() {
  if (!report.value) return;

  if (await copyText(report.value.text)) {
    window.$message?.success('已复制上报清单');
    return;
  }

  window.$message?.error('复制失败，浏览器没有授予剪贴板权限');
}

async function exportCsv() {
  const { blob, filename } = await exportWorklogs(filters.value);
  if (!blob || !filename) {
    window.$message?.error('导出失败');
    return;
  }
  downloadBlob(blob, filename);
}

/* ---------------- 报工录入 ---------------- */

const dialogVisible = ref(false);
const editingId = ref<number | null>(null);
const submitting = ref(false);
const itemOptions = ref<{ label: string; value: number }[]>([]);

const form = reactive({
  item_id: null as number | null,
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
    work_date: row.work_date,
    days: row.days,
    kind: row.kind,
    note: row.note ?? '',
    user_id: row.user?.id ?? null
  });
  itemOptions.value = [{ label: `${row.item_code} ${row.item_title}`, value: row.item_id }];
  dialogVisible.value = true;
}

/** 记录选择框走远程搜索，输入关键词才查，避免一上来就拉全表 */
async function searchItems(keyword: string) {
  const { data } = await fetchItemList({ q: keyword, pageSize: 20 });
  itemOptions.value = (data?.items ?? []).map(item => ({ label: `${item.code} ${item.title}`, value: item.id }));
}

async function submit() {
  if (!form.item_id) {
    window.$message?.warning('先选一条记录');
    return;
  }

  submitting.value = true;
  try {
    const payload = {
      item_id: form.item_id,
      work_date: form.work_date,
      days: Number(form.days),
      kind: form.kind,
      note: form.note || null,
      user_id: form.user_id
    };

    const { error } = editingId.value
      ? await updateWorklog(editingId.value, payload)
      : await createWorklog(payload);

    if (error) return;

    window.$message?.success(editingId.value ? '已更新报工' : '已记一笔工时');
    dialogVisible.value = false;
    await load();
  } finally {
    submitting.value = false;
  }
}

async function remove(row: Api.Worklog.Item) {
  const { error } = await deleteWorklog(row.id);
  if (error) return;
  window.$message?.success('已删除');
  await load();
}

watch([month, projectId, userId], () => {
  page.value = 1;
  load();
});

watch(page, load);

onMounted(() => {
  metaStore.load();
  load();
});
</script>

<template>
  <div class="flex flex-col">
    <PageHeader>
      <template #actions>
        <NButton :disabled="!report" @click="copyReport">
          <template #icon><SvgIcon icon="mdi:content-copy" /></template>
          复制清单
        </NButton>
        <NButton :disabled="!total" @click="exportCsv">
          <template #icon><SvgIcon icon="mdi:download-outline" /></template>
          导出 CSV
        </NButton>
        <NButton type="primary" @click="openCreate">
          <template #icon><SvgIcon icon="mdi:plus" /></template>
          记一笔工时
        </NButton>
      </template>
    </PageHeader>

    <div class="flex flex-col gap-16px lg:flex-row lg:items-start lg:gap-20px">
      <aside class="card-pad w-full shrink-0 lg:w-212px">
        <label class="field-label">月份</label>
        <NSelect v-model:value="month" class="w-full" :options="monthOptions" />

        <div class="my-16px h-1px bg-line" />

        <label class="field-label">项目</label>
        <NSelect
          v-model:value="projectId"
          class="w-full"
          :options="metaStore.projectOptions"
          placeholder="全部项目"
          clearable
        />

        <div class="my-16px h-1px bg-line" />

        <label class="field-label">成员</label>
        <NSelect
          v-model:value="userId"
          class="w-full"
          :options="metaStore.userOptions"
          placeholder="全部成员"
          clearable
        />

        <p class="mt-16px mb-0 text-11px leading-relaxed text-muted">
          口径是人天，支持 0.5 半日。清单只出草稿，发出去之前自己过一遍。
        </p>
      </aside>

      <div class="min-w-0 flex flex-1 flex-col gap-16px">
        <div class="grid grid-cols-2 gap-16px lg:grid-cols-4">
          <MetricCard v-for="metric in metrics" :key="metric.label" v-bind="metric" />
        </div>

        <NSpin :show="loading">
          <section class="card">
            <header class="flex flex-wrap items-baseline gap-10px border-b border-line px-20px py-14px">
              <h3 class="m-0 text-15px font-600 text-ink">上报清单</h3>
              <span class="text-12px text-muted">按记录聚合，一行就是「做了什么 + 多少人天」</span>
            </header>
            <div class="px-20px py-16px">
              <MarkdownBlock v-if="report" :source="report.text" />
            </div>
          </section>

          <section class="card mt-16px">
            <header class="flex flex-wrap items-baseline gap-10px border-b border-line px-20px py-14px">
              <h3 class="m-0 text-15px font-600 text-ink">汇总</h3>
              <NRadioGroup v-model:value="summaryView" size="small">
                <NRadioButton v-for="option in sourceOptions" :key="option.value" :value="option.value">
                  {{ option.label }}
                </NRadioButton>
              </NRadioGroup>
              <span class="ml-auto text-12px tabular-nums text-muted">
                合计 {{ summary?.total_days ?? 0 }} 人天
              </span>
            </header>

            <p v-if="!summaryRows.length" class="m-0 py-16px text-center text-12px text-muted">
              本区间没有报工
            </p>
            <ul v-else class="m-0 list-none px-20px py-6px">
              <li
                v-for="row in summaryRows"
                :key="row.key || row.label"
                class="flex items-center gap-12px border-b border-line py-10px last:border-b-0"
              >
                <span class="min-w-0 flex-1 truncate text-13px text-ink">{{ row.label }}</span>
                <span class="shrink-0 text-11px text-muted">{{ row.item_count }} 条记录</span>
                <span class="w-80px shrink-0 text-right text-14px font-600 tabular-nums text-ink">
                  {{ row.days }}
                </span>
              </li>
            </ul>
          </section>

          <section class="card mt-16px overflow-hidden">
            <header class="flex items-baseline gap-10px border-b border-line px-20px py-14px">
              <h3 class="m-0 text-15px font-600 text-ink">明细</h3>
              <span class="text-12px tabular-nums text-muted">{{ total }} 笔</span>
            </header>

            <NDataTable
              remote
              size="small"
              :bordered="false"
              :data="rows"
              :loading="loading"
              :scroll-x="760"
              :pagination="false"
              :row-key="rowKey"
              :columns="columns"
            >
              <template #empty>
                <p class="m-0 py-16px text-center text-12px text-muted">本区间还没有报工</p>
              </template>
            </NDataTable>

            <footer v-if="total > pageSize" class="flex justify-end border-t border-line px-20px py-12px">
              <NPagination v-model:page="page" :page-size="pageSize" :item-count="total" />
            </footer>
          </section>
        </NSpin>
      </div>
    </div>

    <NModal v-model:show="dialogVisible" preset="card" class="max-w-520px" :title="editingId ? '修改报工' : '记一笔工时'">
      <div class="flex flex-col gap-14px">
        <div>
          <label class="field-label">归属记录</label>
          <NSelect
            v-model:value="form.item_id"
            filterable
            remote
            clearable
            :options="itemOptions"
            :disabled="!!editingId"
            placeholder="输入关键词搜索记录"
            @search="searchItems"
          />
        </div>

        <div class="grid grid-cols-2 gap-14px">
          <div>
            <label class="field-label">报工日期</label>
            <NDatePicker v-model:formatted-value="form.work_date" class="w-full" value-format="yyyy-MM-dd" type="date" />
          </div>
          <div>
            <label class="field-label">人天</label>
            <NInputNumber v-model:value="form.days" class="w-full" :min="0.5" :step="0.5" :precision="1" />
          </div>
        </div>

        <div class="grid grid-cols-2 gap-14px">
          <div>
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
            <NSelect v-model:value="form.kind" :options="kindOptions" />
          </div>
        </div>

        <div>
          <label class="field-label">说明</label>
          <NInput v-model:value="form.note" type="textarea" :rows="3" placeholder="这段时间具体做了什么" />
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

<style scoped></style>
