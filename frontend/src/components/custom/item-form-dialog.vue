<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue';
import type { TreeSelectOption } from 'naive-ui';
import { ITEM_PRIORITIES, ITEM_STATUSES, ITEM_TYPES } from '@/constants/item';
import { itemChangedBus } from '@/utils/event-bus';
import { createItem, fetchItemDetail, fetchSimilarItems, updateItem } from '@/service/api';
import { useMetaStore } from '@/store/modules/meta';

/** 列表里传进来的是摘要（没有描述 / 来源），所以详情字段都按可选处理。 */
export type FormItem = Api.Item.ListItem & Partial<Api.Item.Detail>;

defineOptions({
  name: 'ItemFormDialog'
});

const props = defineProps<{ item?: FormItem | null; defaultProjectId?: number | null }>();

const emit = defineEmits<{ saved: [Api.Item.Detail] }>();

const visible = defineModel<boolean>('visible', { required: true });

const meta = useMetaStore();

const submitting = ref(false);
const loadingDetail = ref(false);
const detailError = ref(false);
const similar = ref<Api.Item.SimilarHit[]>([]);
let detailRequestSequence = 0;

const form = reactive<Api.Item.CreatePayload>({
  title: '',
  type: 'requirement',
  description: '',
  project_id: null,
  dept_id: null,
  source: '',
  assignee_id: null,
  status: 'pending',
  priority: 'medium',
  due_date: null,
  estimated_days: null,
  tag_ids: []
});

const isEdit = computed(() => Boolean(props.item));

const statusOptions = ITEM_STATUSES.map(entry => ({ label: entry.label, value: entry.value }));
const deptOptions = computed(() => toDeptOptions(meta.depts));

/**
 * 列表拿到的是摘要，编辑时再拉一次详情，
 * 否则保存会把描述、来源这几项清空。
 */
function applyDetail(detail: Api.Item.Detail) {
  Object.assign(form, {
    title: detail.title,
    description: detail.description ?? '',
    source: detail.source ?? '',
    dept_id: detail.dept_id,
    estimated_days: detail.estimated_days ?? null,
    tag_ids: detail.tags.map(tag => tag.id)
  });
}

async function loadDetail(targetId: number) {
  const sequence = ++detailRequestSequence;
  loadingDetail.value = true;
  detailError.value = false;
  try {
    const { data, error } = await fetchItemDetail(targetId);
    // 弹窗已切换记录或重新打开时，旧响应不能覆盖当前表单。
    if (sequence !== detailRequestSequence) return;
    if (error || !data) {
      detailError.value = true;
      return;
    }
    applyDetail(data);
  } finally {
    if (sequence === detailRequestSequence) loadingDetail.value = false;
  }
}

async function reset() {
  const target = props.item;
  detailRequestSequence += 1;
  loadingDetail.value = false;
  detailError.value = false;

  Object.assign(form, {
    title: target?.title ?? '',
    type: target?.type ?? 'requirement',
    description: target?.description ?? '',
    project_id: target?.project_id ?? props.defaultProjectId ?? null,
    dept_id: target?.dept_id ?? null,
    source: target?.source ?? '',
    assignee_id: target?.assignee?.id ?? null,
    status: target?.status ?? 'pending',
    priority: target?.priority ?? 'medium',
    due_date: target?.due_date ?? null,
    estimated_days: target?.estimated_days ?? null,
    tag_ids: target?.tags.map(tag => tag.id) ?? []
  });
  similar.value = [];

  if (!target || target.description !== undefined) return;
  await loadDetail(target.id);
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

watch(visible, open => {
  if (open) {
    meta.load();
    reset();
  } else {
    detailRequestSequence += 1;
  }
});

/** 标题失焦时查一次重，把可能的重复项提示出来。 */
async function checkSimilar() {
  if (isEdit.value || form.title.trim().length < 4) {
    similar.value = [];
    return;
  }

  const { data } = await fetchSimilarItems(form.title.trim(), props.item?.id);
  similar.value = data ?? [];
}

async function save() {
  const target = props.item;
  // 编辑态必须拿到完整详情，否则列表摘要里的空描述/来源会把已有内容清掉。
  if (target && (detailError.value || loadingDetail.value)) return;

  submitting.value = true;
  try {
    const payload: Api.Item.CreatePayload = {
      ...form,
      title: form.title.trim(),
      description: form.description || null,
      source: form.source || null
    };

    const { data: saved, error } = target ? await updateItem(target.id, payload) : await createItem(payload);

    if (error || !saved) return;

    window.$message?.success(target ? '已保存' : `已创建 ${saved.code}`);
    itemChangedBus.emit({ id: saved.id, code: saved.code });
    emit('saved', saved);
    visible.value = false;
  } finally {
    submitting.value = false;
  }
}

function submit() {
  if (submitting.value) return;

  if (props.item && detailError.value) {
    window.$message?.warning('详情加载失败，请重试后再保存');
    return;
  }

  if (!form.title.trim()) {
    window.$message?.warning('请填写标题');
    return;
  }

  if (!props.item) {
    void save();
    return;
  }

  window.$dialog?.warning({
    title: '确认保存修改',
    content: `确认保存 ${props.item.code}「${form.title.trim()}」的修改？保存后会更新记录并写入时间线。`,
    positiveText: '确认保存',
    negativeText: '取消',
    onPositiveClick: async () => {
      await save();
    }
  });
}
</script>

<template>
  <NModal
    v-model:show="visible"
    preset="card"
    content-scrollable
    class="item-form-dialog"
    :title="isEdit ? `编辑 ${item?.code}` : '新建记录'"
    style="width: min(760px, calc(100vw - 32px)); max-height: calc(100vh - 32px)"
  >
    <NSpin :show="loadingDetail">
      <NForm label-placement="top" size="medium" :show-feedback="false">
        <NAlert
          v-if="detailError"
          class="mb-16px"
          type="error"
          title="详情加载失败"
          :bordered="false"
        >
          保存会覆盖已有内容，请先重试加载完整详情。
          <div class="mt-8px">
            <NButton size="tiny" @click="item && loadDetail(item.id)">重试</NButton>
          </div>
        </NAlert>

        <NFormItem label="标题" required class="mb-12px">
          <NInput
            v-model:value="form.title"
            maxlength="120"
            show-count
            placeholder="一句话说清问题、需求或要跟进的事项"
            @blur="checkSimilar"
          />
        </NFormItem>

        <NAlert v-if="similar.length" class="mb-16px" type="warning" title="可能已有重复记录" :bordered="false">
          <div v-for="hit in similar" :key="hit.item.id" class="text-12px leading-relaxed">
            <RouterLink :to="{ name: 'ledger_item', params: { id: hit.item.id } }" target="_blank">
              {{ hit.item.code }} · {{ hit.item.title }}
            </RouterLink>
            <span class="text-muted">（相似度 {{ Math.round(hit.score * 100) }}%）</span>
          </div>
        </NAlert>

        <NFormItem label="记录内容" class="mb-10px">
          <NInput
            v-model:value="form.description"
            type="textarea"
            :rows="3"
            placeholder="补充背景、现状或期望结果，支持 Markdown"
          />
        </NFormItem>

        <NDivider title-placement="left" class="!my-4px">归属与计划</NDivider>

        <div class="grid grid-cols-2 gap-x-16px gap-y-12px">
          <NFormItem label="类型">
            <NRadioGroup v-model:value="form.type">
              <NRadioButton v-for="entry in ITEM_TYPES" :key="entry.value" :value="entry.value">
                {{ entry.label }}
              </NRadioButton>
            </NRadioGroup>
          </NFormItem>

          <NFormItem label="优先级">
            <NRadioGroup v-model:value="form.priority">
              <NRadioButton v-for="entry in ITEM_PRIORITIES" :key="entry.value" :value="entry.value">
                {{ entry.label }}
              </NRadioButton>
            </NRadioGroup>
          </NFormItem>

          <NFormItem label="项目">
            <NSelect
              v-model:value="form.project_id"
              :options="meta.projectOptions"
              clearable
              filterable
              placeholder="未归类"
            />
          </NFormItem>

          <NFormItem label="负责人">
            <NSelect
              v-model:value="form.assignee_id"
              :options="meta.userOptions"
              clearable
              filterable
              placeholder="暂不指派"
            />
          </NFormItem>

          <NFormItem label="归属部门">
            <NTreeSelect
              v-model:value="form.dept_id"
              :options="deptOptions"
              clearable
              filterable
              default-expand-all
              placeholder="默认按项目或提出人部门"
            />
          </NFormItem>

          <NFormItem label="截止日期">
            <NDatePicker
              v-model:formatted-value="form.due_date"
              value-format="yyyy-MM-dd"
              type="date"
              clearable
              class="w-full"
            />
          </NFormItem>

          <NFormItem label="估点">
            <NInputNumber
              v-model:value="form.estimated_days"
              class="w-full"
              :min="0"
              :step="0.5"
              :precision="1"
              placeholder="计划投入"
            >
              <template #suffix>人天</template>
            </NInputNumber>
          </NFormItem>

          <NFormItem label="标签">
            <NSelect v-model:value="form.tag_ids" :options="meta.tagOptions" multiple clearable filterable />
          </NFormItem>

          <NFormItem v-if="isEdit" label="状态">
            <NSelect v-model:value="form.status" :options="statusOptions" />
          </NFormItem>

          <NFormItem label="来源" :class="{ 'col-span-2': !isEdit }">
            <NInput v-model:value="form.source" maxlength="120" placeholder="谁提的、哪个群、哪次会议" />
          </NFormItem>
        </div>
      </NForm>
    </NSpin>

    <template #footer>
      <div class="flex flex-wrap items-center justify-end gap-8px">
        <span class="mr-auto inline text-12px text-muted">
          {{ isEdit ? '保存后会写入记录时间线。' : '创建后可以继续补充跟进和工时。' }}
        </span>
        <NButton :disabled="submitting" @click="visible = false">取消</NButton>
        <NButton
          type="primary"
          :loading="submitting"
          :disabled="Boolean(item) && (detailError || loadingDetail)"
          @click="submit"
        >
          <template #icon><SvgIcon :icon="isEdit ? 'mdi:content-save-outline' : 'mdi:plus'" /></template>
          {{ isEdit ? '保存' : '创建记录' }}
        </NButton>
      </div>
    </template>
  </NModal>
</template>

<style scoped></style>
