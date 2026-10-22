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

function startEdit(row: Api.Worklog.Item) {
  editingId.value = row.id;
  Object.assign(form, { work_date: row.work_date, days: row.days, note: row.note ?? '' });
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
  <section class="card-pad">
    <div class="mb-12px flex flex-wrap items-baseline gap-8px">
      <h3 class="m-0 text-14px font-600 text-ink">工时</h3>
      <span class="text-12px tabular-nums text-muted">已报 {{ totalDays }} 人天 · {{ worklogs.length }} 笔</span>
      <span v-if="diffText" class="text-12px" :class="diff && diff > 0 ? 'text-warn' : 'text-muted'">
        {{ diffText }}
      </span>
    </div>

    <p class="mb-12px mt-0 text-12px text-muted">
      估点 {{ estimatedDays ?? '未填' }} 人天（估算口径，可在编辑里改）
    </p>

    <div v-if="canManageWorklogs" class="mb-14px flex flex-col gap-10px rd-8px bg-sunken p-12px">
      <div class="grid grid-cols-[minmax(0,1fr)_90px] gap-8px">
        <div class="flex flex-col gap-4px">
          <span class="text-11px text-muted">日期</span>
          <NDatePicker
            v-model:formatted-value="form.work_date"
            size="small"
            value-format="yyyy-MM-dd"
            type="date"
            class="w-full"
          />
        </div>
        <div class="flex flex-col gap-4px">
          <span class="text-11px text-muted">人天</span>
          <NInputNumber
            v-model:value="form.days"
            size="small"
            :min="0.5"
            :step="0.5"
            :precision="1"
            class="w-full"
          />
        </div>
      </div>
      <div class="flex flex-col gap-4px">
        <span class="text-11px text-muted">说明</span>
        <NInput v-model:value="form.note" size="small" maxlength="200" placeholder="这段时间做了什么（可选）" />
      </div>
      <div class="flex justify-end gap-8px">
        <NButton v-if="editingId" size="small" quaternary @click="resetForm">取消</NButton>
        <NButton size="small" type="primary" :loading="saving" @click="submit">
          {{ editingId ? '保存修改' : '记一笔工时' }}
        </NButton>
      </div>
    </div>

    <p v-if="!worklogs.length" class="m-0 text-13px text-muted">还没有报工</p>
    <div v-else class="worklog-scroll max-h-280px overflow-y-auto">
      <ul class="m-0 list-none p-0 text-13px">
        <li v-for="row in worklogs" :key="row.id" class="border-b border-line py-9px last:border-b-0">
          <div class="flex items-center gap-8px">
            <span class="shrink-0 text-12px tabular-nums text-muted">{{ formatDate(row.work_date) }}</span>
            <span class="rd-4px bg-primary-50 px-6px py-1px text-12px font-600 tabular-nums text-primary">
              {{ row.days }} 人天
            </span>
            <div v-if="canManageWorklogs" class="ml-auto flex shrink-0 items-center gap-2px">
              <NButton size="tiny" quaternary @click="startEdit(row)">编辑</NButton>
              <NButton size="tiny" quaternary type="error" @click="remove(row)">删除</NButton>
            </div>
          </div>
          <p class="mt-4px mb-0 break-words text-12px leading-relaxed text-ink-soft">{{ row.note || '—' }}</p>
        </li>
      </ul>
    </div>
  </section>
</template>

<style scoped>
.worklog-scroll {
  scrollbar-color: var(--th-line-strong) transparent;
  scrollbar-width: thin;
}

.worklog-scroll::-webkit-scrollbar {
  width: 6px;
}

.worklog-scroll::-webkit-scrollbar-thumb {
  border-radius: 999px;
  background: var(--th-line-strong);
}
</style>
