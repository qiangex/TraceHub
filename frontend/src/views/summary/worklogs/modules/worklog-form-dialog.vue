<script setup lang="ts">
import { reactive, ref, watch } from 'vue';
import dayjs from 'dayjs';
import type { TreeSelectOption } from 'naive-ui';
import { fetchItemList, fetchWorklogs } from '@/service/api';
import { useWorklogMutations } from '@/hooks/business/worklog';
import { useAuthStore } from '@/store/modules/auth';
import { useMetaStore } from '@/store/modules/meta';

defineOptions({
  name: 'WorklogFormDialog'
});

const props = defineProps<{
  worklog?: Api.Worklog.Item | null;
}>();

const visible = defineModel<boolean>('visible', { required: true });

const emit = defineEmits<{
  saved: [];
}>();

interface ItemOption {
  label: string;
  value: number;
  title: string;
  projectId: number | null;
}

const metaStore = useMetaStore();
const authStore = useAuthStore();
const { saving, saveWorklog } = useWorklogMutations();

const itemOptions = ref<ItemOption[]>([]);
const deptOptions = ref<TreeSelectOption[]>([]);
const submitting = ref(false);
const currentUserId = Number(authStore.userInfo.userId) || null;
const currentDeptId = authStore.userInfo.deptId ?? null;

const form = reactive({
  item_id: null as number | null,
  title: '',
  content: '',
  project_id: null as number | null,
  dept_id: currentDeptId,
  work_date: dayjs().format('YYYY-MM-DD'),
  days: 1,
  kind: 'actual' as Api.Worklog.Kind,
  note: '',
  user_id: currentUserId
});

const kindOptions = [
  { label: '实际报工', value: 'actual' as const },
  { label: '事后调整', value: 'adjust' as const }
];

function resetForm() {
  const worklog = props.worklog;

  if (!worklog) {
    Object.assign(form, {
      item_id: null,
      title: '',
      content: '',
      project_id: null,
      dept_id: currentDeptId,
      work_date: dayjs().format('YYYY-MM-DD'),
      days: 1,
      kind: 'actual',
      note: '',
      user_id: currentUserId
    });
    itemOptions.value = [];
    return;
  }

  Object.assign(form, {
    item_id: worklog.item_id ?? null,
    title: worklog.title,
    content: worklog.content,
    project_id: worklog.project_id ?? null,
    dept_id: worklog.dept_id,
    work_date: worklog.work_date,
    days: worklog.days,
    kind: worklog.kind,
    note: worklog.note ?? '',
    user_id: worklog.user?.id ?? null
  });
  itemOptions.value = worklog.item_id
    ? [
        {
          label: `${worklog.item_code} ${worklog.item_title}`,
          value: worklog.item_id,
          title: worklog.item_title,
          projectId: worklog.project_id ?? null
        }
      ]
    : [];
}

function toDeptOptions(nodes: Api.Dept.Brief[]): TreeSelectOption[] {
  return nodes.map(node => {
    const children = toDeptOptions(node.children ?? []);
    return {
      label: node.dept_name,
      key: node.id,
      disabled: node.status === '1' && node.id !== form.dept_id,
      ...(children.length ? { children } : {})
    };
  });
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

  form.title = item.title;
  form.project_id = item.projectId;
}

async function save() {
  if (saving.value) return;
  if (!form.title.trim()) return;

  const createPayload: Api.Worklog.Payload = {
    item_id: form.item_id,
    title: form.title.trim(),
    content: form.content.trim(),
    project_id: form.project_id,
    dept_id: form.dept_id,
    work_date: form.work_date,
    days: Number(form.days),
    kind: form.kind,
    note: form.note || null,
    user_id: form.user_id
  };
  const updatePayload: Api.Worklog.UpdatePayload = {
    title: createPayload.title,
    content: createPayload.content,
    project_id: createPayload.project_id,
    dept_id: createPayload.dept_id,
    work_date: createPayload.work_date,
    days: createPayload.days,
    kind: createPayload.kind,
    note: createPayload.note,
    user_id: createPayload.user_id
  };

  const saved = await saveWorklog(props.worklog?.id ?? null, createPayload, updatePayload);

  if (!saved) return;

  window.$message?.success(props.worklog ? '已更新报工' : '已记一笔工时');
  visible.value = false;
  emit('saved');
}

function formatDays(value: number) {
  return Number(value.toFixed(2)).toLocaleString('zh-CN', { maximumFractionDigits: 2 });
}

async function loadSameDayDays(): Promise<number | null> {
  const effectiveUserId = form.user_id ?? (Number(authStore.userInfo.userId) || null);

  if (!effectiveUserId) return 0;

  const { data, error } = await fetchWorklogs({
    user_id: effectiveUserId,
    date_from: form.work_date,
    date_to: form.work_date,
    page: 1,
    pageSize: 200
  });

  if (error) return null;

  return (data?.items ?? [])
    .filter(row => row.id !== props.worklog?.id)
    .reduce((total, row) => total + Number(row.days), 0);
}

async function submit() {
  if (submitting.value || saving.value) return;
  submitting.value = true;

  try {
    await checkAndSave();
  } finally {
    submitting.value = false;
  }
}

async function checkAndSave() {
  if (!form.title.trim()) {
    window.$message?.warning('请填写标题');
    return;
  }

  if (!form.work_date) {
    window.$message?.warning('请选择报工日期');
    return;
  }

  const days = Number(form.days);
  if (!Number.isFinite(days) || days <= 0) {
    window.$message?.warning('请填写有效的人天');
    return;
  }

  const sameDayDays = await loadSameDayDays();
  if (sameDayDays === null) return;

  const totalDays = Number((sameDayDays + days).toFixed(2));
  const exceedsOneDay = totalDays > 1;

  if (!props.worklog && !exceedsOneDay) {
    await save();
    return;
  }

  window.$dialog?.warning({
    title: exceedsOneDay ? '确认超出单日工时' : '确认保存修改',
    content: exceedsOneDay
      ? `该成员 ${form.work_date} 已记录 ${formatDays(sameDayDays)} 人天，本次 ${formatDays(days)} 人天，累计将达到 ${formatDays(totalDays)} 人天。确认继续保存？`
      : `确认把 ${form.work_date} 的报工修改为 ${formatDays(days)} 人天？`,
    positiveText: exceedsOneDay ? '仍然保存' : '确认保存',
    negativeText: '取消',
    onPositiveClick: async () => {
      await save();
    }
  });
}

watch(
  [visible, () => props.worklog],
  ([isVisible]) => {
    if (isVisible) {
      resetForm();
      deptOptions.value = toDeptOptions(metaStore.depts);
    }
  },
  { immediate: true }
);
</script>

<template>
  <NModal
    v-model:show="visible"
    preset="card"
    content-scrollable
    :title="worklog ? '修改报工' : '记一笔工时'"
    style="width: min(680px, calc(100vw - 32px)); max-height: calc(100vh - 32px)"
  >
    <div class="flex flex-col gap-14px">
      <div>
        <label class="field-label">标题</label>
        <NInput
          v-model:value="form.title"
          maxlength="255"
          show-count
          placeholder="例如：档案借阅接口联调"
        />
      </div>

      <div>
        <label class="field-label">工作内容</label>
        <NInput
          v-model:value="form.content"
          type="textarea"
          :rows="3"
          maxlength="255"
          show-count
          placeholder="补充具体做了什么（可选）"
        />
      </div>

      <div class="grid gap-x-14px gap-y-12px sm:grid-cols-2">
        <div>
          <label class="field-label">关联记录</label>
          <NSelect
            v-model:value="form.item_id"
            filterable
            remote
            clearable
            :options="itemOptions"
            :disabled="!!worklog"
            placeholder="需要时再搜索关联记录"
            @search="searchItems"
            @update:value="selectItem"
          />
        </div>

        <div>
          <label class="field-label">项目</label>
          <NSelect
            v-model:value="form.project_id"
            clearable
            filterable
            :options="metaStore.projectOptions"
            placeholder="未归类"
          />
        </div>

        <div>
          <label class="field-label">归属部门</label>
          <NTreeSelect
            v-model:value="form.dept_id"
            :options="deptOptions"
            clearable
            filterable
            default-expand-all
            placeholder="请选择归属部门"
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

        <div>
          <label class="field-label">报工人</label>
          <NSelect
            v-model:value="form.user_id"
            clearable
            :options="metaStore.userOptions"
            placeholder="请选择报工人"
          />
        </div>

        <div>
          <label class="field-label">类别</label>
          <NSelect v-model:value="form.kind" :options="kindOptions" />
        </div>

        <div>
          <label class="field-label">说明</label>
          <NInput v-model:value="form.note" type="textarea" :rows="2" placeholder="补充说明" />
        </div>
      </div>
    </div>

    <template #footer>
      <div class="flex justify-end gap-8px">
        <NButton secondary type="warning" @click="visible = false">取消</NButton>
        <NButton type="primary" :loading="saving" :disabled="submitting || saving" @click="submit">
          保存
        </NButton>
      </div>
    </template>
  </NModal>
</template>

<style scoped></style>
