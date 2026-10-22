<script setup lang="ts">
import { reactive, ref, watch } from 'vue';
import dayjs from 'dayjs';
import type { TreeSelectOption } from 'naive-ui';
import { fetchItemList } from '@/service/api';
import { useWorklogMutations } from '@/hooks/business/worklog';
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
const { saving, saveWorklog } = useWorklogMutations();

const itemOptions = ref<ItemOption[]>([]);
const deptOptions = ref<TreeSelectOption[]>([]);

const form = reactive({
  item_id: null as number | null,
  content: '',
  project_id: null as number | null,
  dept_id: null as number | null,
  work_date: dayjs().format('YYYY-MM-DD'),
  days: 1,
  kind: 'actual' as Api.Worklog.Kind,
  note: '',
  user_id: null as number | null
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
      content: '',
      project_id: null,
      dept_id: null,
      work_date: dayjs().format('YYYY-MM-DD'),
      days: 1,
      kind: 'actual',
      note: '',
      user_id: null
    });
    itemOptions.value = [];
    return;
  }

  Object.assign(form, {
    item_id: worklog.item_id ?? null,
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

  form.content = item.title;
  form.project_id = item.projectId;
}

async function save() {
  if (!form.content.trim()) return;

  const createPayload: Api.Worklog.Payload = {
    item_id: form.item_id,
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

function submit() {
  if (!form.content.trim()) {
    window.$message?.warning('请填写工作内容');
    return;
  }

  if (!props.worklog) {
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
    style="width: min(520px, calc(100vw - 32px)); max-height: calc(100vh - 32px)"
  >
    <div class="flex flex-col gap-14px">
      <div>
        <label class="field-label">工作内容</label>
        <NInput v-model:value="form.content" maxlength="255" show-count placeholder="例如：档案借阅接口联调" />
      </div>

      <div>
        <label class="field-label">关联记录（可选）</label>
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
        <label class="field-label">归属部门</label>
        <NTreeSelect
          v-model:value="form.dept_id"
          :options="deptOptions"
          clearable
          filterable
          default-expand-all
          placeholder="默认按记录、项目或报工人部门"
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
          placeholder="默认记在自己头上"
        />
      </div>

      <div>
        <label class="field-label">类别</label>
        <NSelect v-model:value="form.kind" :options="kindOptions" />
      </div>

      <div>
        <label class="field-label">说明</label>
        <NInput v-model:value="form.note" type="textarea" :rows="3" placeholder="补充说明（可选）" />
      </div>
    </div>

    <template #footer>
      <div class="flex justify-end gap-8px">
        <NButton @click="visible = false">取消</NButton>
        <NButton type="primary" :loading="saving" @click="submit">保存</NButton>
      </div>
    </template>
  </NModal>
</template>

<style scoped></style>
