<script setup lang="ts">
import { ref } from 'vue';
import { createItemLog, summarizeItem } from '@/service/api';
import { useAuthStore } from '@/store/modules/auth';

/** 跟进记录：写一条进展，或者让 AI 把已有的进展汇总成一段话。 */
const props = defineProps<{ itemId: number; logs: Api.Item.Log[] }>();

const emit = defineEmits<{ changed: [] }>();

const authStore = useAuthStore();

const comment = ref('');
const submitting = ref(false);
const summarizing = ref(false);
const summary = ref<string | null>(null);

async function addComment() {
  const body = comment.value.trim();

  if (!body) return;

  submitting.value = true;
  try {
    const { error } = await createItemLog(props.itemId, body);

    if (error) return;

    comment.value = '';
    summary.value = null;
    emit('changed');
  } finally {
    submitting.value = false;
  }
}

async function summarize() {
  summarizing.value = true;
  try {
    const { data } = await summarizeItem(props.itemId);

    if (!data) return;

    summary.value = data.summary;

    if (data.source === 'fallback') {
      window.$message?.info('未配置大模型，已使用内置摘要');
    }
  } finally {
    summarizing.value = false;
  }
}
</script>

<template>
  <section class="card-pad">
    <div class="mb-12px flex items-center justify-between gap-12px">
      <h3 class="m-0 text-14px font-600 text-ink">跟进记录</h3>
      <NButton size="small" :loading="summarizing" @click="summarize">
        <template #icon><SvgIcon icon="mdi:creation-outline" /></template>
        AI 总结
      </NButton>
    </div>

    <NAlert v-if="summary" class="mb-14px" type="success" :bordered="false" closable @close="summary = null">
      <p class="m-0 text-13px leading-relaxed whitespace-pre-wrap">{{ summary }}</p>
    </NAlert>

    <div v-if="authStore.canWrite" class="mb-16px flex items-start gap-10px">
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

<style scoped></style>
