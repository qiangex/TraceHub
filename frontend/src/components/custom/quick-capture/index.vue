<script setup lang="ts">
import { NAlert, NButton, NInput, NModal } from 'naive-ui'
import { ref, watch } from 'vue'

import { ITEM_TYPES, PRIORITIES, labelOf } from '@/constants'
import { parseWithAi, quickAddWithAi } from '@/service/api'
import type { ItemDetail, ParseDraft } from '@/typings/api'
import { itemChangedBus } from '@/utils/event-bus'
import { message } from '@/utils/feedback'

const visible = defineModel<boolean>({ required: true })
const emit = defineEmits<{ created: [ItemDetail] }>()

const text = ref('')
const draft = ref<ParseDraft | null>(null)
const parsing = ref(false)
const submitting = ref(false)

/** 识别依据的中文名，避免直接把后端的字段名摆给用户看。 */
const SIGNAL_LABELS: Record<string, string> = {
  type: '类型',
  priority: '优先级',
  due_date: '时间',
  project: '项目',
  assignee: '负责人',
  tags: '标签',
  llm: '大模型',
}

watch(visible, (open) => {
  if (open) return
  text.value = ''
  draft.value = null
})

async function parse() {
  if (!text.value.trim()) {
    message()?.warning('先说说要记什么')
    return
  }
  parsing.value = true
  try {
    draft.value = await parseWithAi(text.value.trim())
  } finally {
    parsing.value = false
  }
}

async function confirm() {
  if (!text.value.trim()) return
  submitting.value = true
  try {
    const item = await quickAddWithAi(text.value.trim(), draft.value?.project_id ?? null)
    message()?.success(`已记录 ${item.code}`)
    itemChangedBus.emit({ id: item.id, code: item.code })
    emit('created', item)
    visible.value = false
  } finally {
    submitting.value = false
  }
}
</script>

<template>
  <NModal v-model:show="visible" preset="card" title="快速记录" style="max-width: 600px">
    <NInput
      v-model:value="text"
      type="textarea"
      :rows="3"
      maxlength="2000"
      placeholder="例如：客户 A 交付需要新增导出功能，下周五前给管理员"
    />

    <div class="mt-3 flex flex-wrap items-center gap-3">
      <NButton size="small" :loading="parsing" @click="parse">解析一下</NButton>
      <span class="text-xs text-muted">直接记录也可以，解析只是让你先确认识别结果</span>
    </div>

    <NAlert v-if="draft" class="mt-4" :bordered="false" type="success">
      <dl class="grid grid-cols-[64px_1fr] gap-x-3 gap-y-1.5 text-[13px]">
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
          {{ draft.matched.map((key) => SIGNAL_LABELS[key] ?? key).join('、') || '无' }}
          · 置信度 {{ Math.round(draft.confidence * 100) }}%
          · {{ draft.source === 'llm' ? '大模型' : '内置规则' }}
        </dd>
      </dl>

      <NAlert v-if="draft.similar.length" class="mt-3" type="warning" :bordered="false" title="可能重复">
        <div v-for="hit in draft.similar" :key="hit.item.id" class="text-xs">
          {{ hit.item.code }} · {{ hit.item.title }}（{{ Math.round(hit.score * 100) }}%）
        </div>
      </NAlert>
    </NAlert>

    <div class="mt-4 flex justify-end gap-2">
      <NButton @click="visible = false">取消</NButton>
      <NButton type="primary" :loading="submitting" @click="confirm">记录</NButton>
    </div>
  </NModal>
</template>
