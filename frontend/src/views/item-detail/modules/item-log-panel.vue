<script setup lang="ts">
import { NAlert, NButton, NInput } from 'naive-ui'
import { Sparkles } from 'lucide-vue-next'
import { ref } from 'vue'

import ItemTimeline from '@/components/custom/item-timeline/index.vue'
import { createItemLog, summarizeItem } from '@/service/api'
import { useAuthStore } from '@/store/modules/auth'
import type { UpdateLog } from '@/typings/api'
import { message } from '@/utils/feedback'

/** 跟进记录：写一条进展，或者让 AI 把已有的进展汇总成一段话。 */
const props = defineProps<{ itemId: number; logs: UpdateLog[] }>()
const emit = defineEmits<{ changed: [] }>()

const authStore = useAuthStore()

const comment = ref('')
const submitting = ref(false)
const summarizing = ref(false)
const summary = ref<string | null>(null)

async function addComment() {
  const body = comment.value.trim()
  if (!body) return

  submitting.value = true
  try {
    await createItemLog(props.itemId, body)
    comment.value = ''
    summary.value = null
    emit('changed')
  } finally {
    submitting.value = false
  }
}

async function summarize() {
  summarizing.value = true
  try {
    const result = await summarizeItem(props.itemId)
    summary.value = result.summary
    if (result.source === 'fallback') {
      message()?.info('未配置大模型，已使用内置摘要')
    }
  } finally {
    summarizing.value = false
  }
}
</script>

<template>
  <section class="card-pad">
    <div class="mb-3 flex items-center justify-between gap-3">
      <h3 class="m-0 text-sm font-semibold text-ink">跟进记录</h3>
      <NButton size="small" :loading="summarizing" @click="summarize">
        <template #icon><Sparkles :size="14" /></template>
        AI 总结
      </NButton>
    </div>

    <NAlert v-if="summary" class="mb-3.5" type="success" :bordered="false" closable @close="summary = null">
      <p class="m-0 text-[13px] leading-relaxed whitespace-pre-wrap">{{ summary }}</p>
    </NAlert>

    <div v-if="authStore.canWrite" class="mb-4 flex items-start gap-2.5">
      <NInput
        v-model:value="comment"
        type="textarea"
        :rows="2"
        maxlength="2000"
        placeholder="补充一条进展、沟通结论或遇到的情况（Ctrl+Enter 提交）"
        @keyup.ctrl.enter="addComment"
      />
      <NButton type="primary" :loading="submitting" @click="addComment">添加</NButton>
    </div>

    <ItemTimeline :logs="logs" />
  </section>
</template>
