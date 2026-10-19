<script setup lang="ts">
import { ref } from 'vue';
import { ITEM_TYPES, PRIORITIES, labelOf } from '@/constants/business';
import { itemChangedBus } from '@/utils/event-bus';
import { parseWithAi, quickAddWithAi } from '@/service/api';

/**
 * 一句话快速记录。
 *
 * 触发按钮长在顶栏上，因此在组件内部自己渲染按钮 + 弹窗，
 * 用到它的地方不用再管开关状态。
 */
defineOptions({
  name: 'QuickCapture'
});

const visible = ref(false);
const text = ref('');
const draft = ref<Api.Ai.ParseDraft | null>(null);
const parsing = ref(false);
const submitting = ref(false);

/** 识别依据的中文名，避免直接把后端的字段名摆给用户看。 */
const SIGNAL_LABELS: Record<string, string> = {
  type: '类型',
  priority: '优先级',
  due_date: '时间',
  project: '项目',
  assignee: '负责人',
  tags: '标签',
  llm: '大模型'
};

function open() {
  visible.value = true;
}

function handleVisibleChange(show: boolean) {
  if (show) return;

  text.value = '';
  draft.value = null;
}

async function parse() {
  if (!text.value.trim()) {
    window.$message?.warning('先说说要记什么');
    return;
  }

  parsing.value = true;
  try {
    const { data } = await parseWithAi(text.value.trim());
    draft.value = data ?? null;
  } finally {
    parsing.value = false;
  }
}

async function confirm() {
  if (!text.value.trim()) return;

  submitting.value = true;
  try {
    const { data: item, error } = await quickAddWithAi(text.value.trim(), draft.value?.project_id ?? null);

    if (error || !item) return;

    window.$message?.success(`已记录 ${item.code}`);
    itemChangedBus.emit({ id: item.id, code: item.code });
    visible.value = false;
  } finally {
    submitting.value = false;
  }
}
</script>

<template>
  <NButton quaternary circle title="快速记录" @click="open">
    <template #icon>
      <SvgIcon icon="mdi:lightning-bolt-outline" class="text-icon" />
    </template>
  </NButton>

  <NModal
    v-model:show="visible"
    preset="card"
    content-scrollable
    title="快速记录"
    style="width: min(600px, calc(100vw - 32px)); max-height: calc(100vh - 32px)"
    @update:show="handleVisibleChange"
  >
    <NInput
      v-model:value="text"
      type="textarea"
      :rows="3"
      maxlength="2000"
      placeholder="例如：客户 A 交付需要新增导出功能，下周五前给管理员"
    />

    <div class="mt-12px flex flex-wrap items-center gap-12px">
      <NButton size="small" :loading="parsing" @click="parse">解析一下</NButton>
      <span class="text-12px text-muted">直接记录也可以，解析只是让你先确认识别结果</span>
    </div>

    <NAlert v-if="draft" class="mt-16px" :bordered="false" type="success">
      <dl class="grid grid-cols-[64px_1fr] gap-x-12px gap-y-6px text-13px">
        <dt class="text-muted">标题</dt>
        <dd class="m-0">{{ draft.title }}</dd>
        <dt class="text-muted">类型</dt>
        <dd class="m-0">{{ labelOf(ITEM_TYPES, draft.type) }}</dd>
        <dt class="text-muted">优先级</dt>
        <dd class="m-0">{{ labelOf(PRIORITIES, draft.priority) }}</dd>
        <dt class="text-muted">截止</dt>
        <dd class="m-0">{{ draft.due_date ?? '未识别' }}</dd>
        <dt class="text-muted">项目</dt>
        <dd class="m-0">{{ draft.project_name ?? '未识别' }}</dd>
        <dt class="text-muted">负责人</dt>
        <dd class="m-0">{{ draft.assignee_name ?? '未识别' }}</dd>
        <dt class="text-muted">识别依据</dt>
        <dd class="m-0 text-muted">
          {{ draft.matched.map(key => SIGNAL_LABELS[key] ?? key).join('、') || '无' }}
          · 置信度 {{ Math.round(draft.confidence * 100) }}% · {{ draft.source === 'llm' ? '大模型' : '内置规则' }}
        </dd>
      </dl>

      <NAlert v-if="draft.similar.length" class="mt-12px" type="warning" :bordered="false" title="可能重复">
        <div v-for="hit in draft.similar" :key="hit.item.id" class="text-12px">
          {{ hit.item.code }} · {{ hit.item.title }}（{{ Math.round(hit.score * 100) }}%）
        </div>
      </NAlert>
    </NAlert>

    <template #footer>
      <div class="flex justify-end gap-8px">
        <NButton @click="visible = false">取消</NButton>
        <NButton type="primary" :loading="submitting" @click="confirm">记录</NButton>
      </div>
    </template>
  </NModal>
</template>

<style scoped></style>
