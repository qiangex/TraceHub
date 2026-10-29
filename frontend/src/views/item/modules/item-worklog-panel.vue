<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue';
import dayjs from 'dayjs';
import { fetchWorklogs } from '@/service/api';
import { WORKLOG_WRITE_MENU_KEYS } from '@/constants/menu-access';
import { useAuth } from '@/hooks/business/auth';
import { useWorklogMutations } from '@/hooks/business/worklog';
import { formatDate } from '@/utils/common';

defineOptions({
  name: 'ItemWorklogPanel'
});

/**
 * 记录详情里的报工面板。
 *
 * 处理记录时顺手就报了，不用切到「工时统计」页 —— 报工入口贴着记录，数据才记得住。
 * 单位是人天（0.5 步进），和工时统计页共用同一套接口。
 */
const props = defineProps<{ itemId: number; estimatedDays?: number | null }>();

const emit = defineEmits<{ changed: [] }>();

const { hasMenuAccess } = useAuth();
const { saving, saveWorklog, removeWorklog } = useWorklogMutations();
const canManageWorklogs = computed(() => hasMenuAccess(WORKLOG_WRITE_MENU_KEYS));

const worklogs = ref<Api.Worklog.Item[]>([]);
const loading = ref(false);
const editingId = ref<number | null>(null);
const formVisible = ref(false);

const form = reactive({
  work_date: dayjs().format('YYYY-MM-DD'),
  days: 1,
  note: ''
});

const totalDays = computed(() => Number(worklogs.value.reduce((sum, row) => sum + row.days, 0).toFixed(2)));

/** 实际 - 估点：正数超出，负数还有余量 */
const diff = computed(() => {
  if (!props.estimatedDays) return null;
  return Number((totalDays.value - props.estimatedDays).toFixed(2));
});

const diffText = computed(() => {
  if (diff.value === null) return '';
  if (diff.value === 0) return '与估点持平';
  return diff.value > 0 ? `超出 ${diff.value} 人天` : `未用完 ${Math.abs(diff.value)} 人天`;
});

const effortPercent = computed(() => {
  const estimated = Number(props.estimatedDays ?? 0);

  if (estimated <= 0) return null;
  return Math.min(100, Math.round((totalDays.value / estimated) * 100));
});

async function load() {
  loading.value = true;
  try {
    const { data } = await fetchWorklogs({ item_id: props.itemId, pageSize: 50 });
    worklogs.value = data?.items ?? [];
  } finally {
    loading.value = false;
  }
}

function resetForm() {
  editingId.value = null;
  Object.assign(form, { work_date: dayjs().format('YYYY-MM-DD'), days: 1, note: '' });
}

function closeForm() {
  resetForm();
  formVisible.value = false;
}

function openCreateForm() {
  resetForm();
  formVisible.value = true;
}

function startEdit(row: Api.Worklog.Item) {
  resetForm();
  editingId.value = row.id;
  Object.assign(form, { work_date: row.work_date, days: row.days, note: row.note ?? '' });
  formVisible.value = true;
}

async function submit() {
  if (!form.days || form.days <= 0) {
    window.$message?.warning('人天要大于 0');
    return;
  }

  const payload: Api.Worklog.Payload = {
    item_id: props.itemId,
    work_date: form.work_date,
    days: Number(form.days),
    note: form.note || null
  };
  const saved = await saveWorklog(editingId.value, payload);

  if (!saved) return;

  window.$message?.success(editingId.value ? '已更新报工' : '已记一笔工时');
  resetForm();
  formVisible.value = false;
  await load();
  emit('changed');
}

function remove(row: Api.Worklog.Item) {
  window.$dialog?.warning({
    title: '删除报工',
    content: `确认删除 ${row.work_date} 的 ${row.days} 人天？`,
    positiveText: '删除',
    negativeText: '取消',
    onPositiveClick: async () => {
      const removed = await removeWorklog(row.id);

      if (!removed) return;

      window.$message?.success('已删除');
      await load();
      emit('changed');
    }
  });
}

onMounted(load);
</script>

<template>
  <section class="record-panel__section worklog-panel">
    <div class="worklog-head">
      <div class="worklog-head__identity">
        <span class="worklog-head__icon">
          <SvgIcon icon="mdi:clock-edit-outline" />
        </span>
        <div class="min-w-0">
          <div class="flex flex-wrap items-baseline gap-x-7px gap-y-2px">
            <h3 class="m-0 text-14px font-650 text-ink">工时</h3>
            <span class="text-11px tabular-nums text-muted">
              已报 {{ totalDays }} 人天 · {{ worklogs.length }} 笔
            </span>
          </div>
          <p class="worklog-caption">
            估点 {{ estimatedDays ?? '未填' }} 人天
            <span v-if="diffText" :class="diff && diff > 0 ? 'text-warn' : 'text-muted'">· {{ diffText }}</span>
          </p>
        </div>
      </div>

      <NButton v-if="canManageWorklogs" size="tiny" type="primary" secondary @click="openCreateForm">
        <template #icon>
          <SvgIcon icon="mdi:plus" />
        </template>
        记工时
      </NButton>
    </div>

    <div v-if="effortPercent !== null" class="worklog-progress" :class="{ 'worklog-progress--over': diff && diff > 0 }">
      <span :style="{ width: `${effortPercent}%` }" />
    </div>

    <div class="worklog-body">
      <div v-if="!worklogs.length" class="worklog-empty">
        <SvgIcon icon="mdi:clock-outline" />
        <span>暂无报工记录</span>
      </div>
      <div v-else class="worklog-list-wrap">
        <ul class="worklog-list">
          <li v-for="row in worklogs" :key="row.id" class="worklog-row">
            <div class="flex items-center gap-8px">
              <span class="shrink-0 text-11px tabular-nums text-muted">{{ formatDate(row.work_date) }}</span>
              <span class="rd-4px bg-primary-50 px-5px py-1px text-11px font-600 tabular-nums text-primary">
                {{ row.days }} 人天
              </span>
              <div v-if="canManageWorklogs" class="ml-auto flex shrink-0 items-center gap-2px">
                <NButton size="tiny" quaternary @click="startEdit(row)">编辑</NButton>
                <NButton size="tiny" quaternary type="error" @click="remove(row)">删除</NButton>
              </div>
            </div>
            <p v-if="row.note" class="mt-1px mb-0 break-words text-11px leading-snug text-ink-soft">
              {{ row.note }}
            </p>
          </li>
        </ul>
      </div>
    </div>

    <NModal
      v-model:show="formVisible"
      preset="card"
      :title="editingId ? '编辑工时' : '记一笔工时'"
      style="width: min(460px, calc(100vw - 32px))"
      @after-leave="resetForm"
    >
      <div class="flex flex-col gap-14px">
        <div class="grid grid-cols-[minmax(0,1fr)_120px] gap-12px">
          <div>
            <label class="field-label">报工日期</label>
            <NDatePicker
              v-model:formatted-value="form.work_date"
              value-format="yyyy-MM-dd"
              type="date"
              class="w-full"
            />
          </div>
          <div>
            <label class="field-label">人天</label>
            <NInputNumber
              v-model:value="form.days"
              :min="0.5"
              :step="0.5"
              :precision="1"
              class="w-full"
            />
          </div>
        </div>
        <div>
          <label class="field-label">说明</label>
          <NInput
            v-model:value="form.note"
            type="textarea"
            :rows="3"
            maxlength="200"
            show-count
            placeholder="这段时间做了什么（可选）"
          />
        </div>
      </div>

      <template #footer>
        <div class="flex justify-end gap-8px">
          <NButton size="small" @click="closeForm">取消</NButton>
          <NButton size="small" type="primary" :loading="saving" @click="submit">保存</NButton>
        </div>
      </template>
    </NModal>
  </section>
</template>

<style scoped>
.worklog-panel {
  display: flex;
  flex-direction: column;
  overflow: hidden;
}

.worklog-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 10px;
  padding: 11px 16px 10px;
  border-bottom: 1px solid var(--th-line);
  background: var(--th-panel);
}

.worklog-head__identity {
  display: flex;
  min-width: 0;
  align-items: flex-start;
  gap: 9px;
}

.worklog-head__icon {
  display: grid;
  width: 26px;
  height: 26px;
  flex: 0 0 auto;
  place-items: center;
  border: 1px solid color-mix(in srgb, rgb(var(--primary-color)) 14%, transparent);
  border-radius: 8px;
  background: rgb(var(--primary-color) / 0.08);
  color: rgb(var(--primary-color));
  font-size: 14px;
}

.worklog-caption {
  margin: 3px 0 0;
  color: var(--th-muted);
  font-size: 10.5px;
  line-height: 1.5;
}

.worklog-progress {
  height: 2px;
  margin-top: 6px;
  overflow: hidden;
  border-radius: 999px;
  background: color-mix(in srgb, var(--th-line) 72%, transparent);
}

.worklog-progress > span {
  display: block;
  height: 100%;
  border-radius: inherit;
  background: rgb(var(--primary-color));
  transition: width 200ms ease;
}

.worklog-progress--over > span {
  background: var(--th-warn);
}

.worklog-empty {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-top: 6px;
  padding-top: 6px;
  border-top: 1px dashed var(--th-line);
  color: var(--th-muted);
  font-size: 11px;
}

.worklog-empty svg {
  font-size: 14px;
}

.worklog-list {
  display: flex;
  flex-direction: column;
  gap: 5px;
  margin: 0;
  padding: 0;
  list-style: none;
}

.worklog-row {
  padding: 5px 8px;
  border: 1px solid var(--th-line);
  border-radius: 7px;
  background: var(--th-panel);
  font-size: 11.5px;
}

.worklog-body {
  min-height: 0;
  flex: 1 1 0;
  overflow-y: auto;
  padding: 8px 16px 12px;
  scrollbar-color: var(--th-line-strong) transparent;
  scrollbar-width: thin;
}

.worklog-list-wrap {
  margin-top: 6px;
}

.worklog-body::-webkit-scrollbar {
  width: 6px;
}

.worklog-body::-webkit-scrollbar-thumb {
  border-radius: 999px;
  background: var(--th-line-strong);
}
</style>
