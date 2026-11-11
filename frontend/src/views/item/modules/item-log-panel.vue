<script setup lang="ts">
import { computed, ref } from 'vue';
import { RECORD_WRITE_MENU_KEYS } from '@/constants/menu-access';
import { useAuth } from '@/hooks/business/auth';
import { createItemLog, summarizeItem } from '@/service/api';

defineOptions({
  name: 'ItemLogPanel'
});

/** 跟进记录：写一条进展，或者让 AI 把已有的进展汇总成一段话。 */
const props = defineProps<{ itemId: number; logs?: Api.Item.Log[] }>();

const emit = defineEmits<{ changed: [] }>();

const { hasMenuAccess } = useAuth();
const canManageLogs = computed(() => hasMenuAccess(RECORD_WRITE_MENU_KEYS));

const comment = ref('');
const submitting = ref(false);
const summarizing = ref(false);
const summary = ref<string | null>(null);
const safeLogs = computed(() => props.logs ?? []);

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
  <section class="record-panel__section record-log-panel">
    <div class="mb-10px flex items-center justify-between gap-12px">
      <div class="flex items-baseline gap-8px">
        <h3 class="m-0 text-14px font-600 text-ink">跟进记录</h3>
        <span class="text-11px tabular-nums text-muted">{{ safeLogs.length }} 条</span>
      </div>
      <NButton size="small" type="primary" secondary :loading="summarizing" @click="summarize">
        <template #icon><SvgIcon icon="mdi:creation-outline" /></template>
        AI 总结
      </NButton>
    </div>

    <NAlert v-if="summary" class="mb-10px" type="success" :bordered="false" closable @close="summary = null">
      <p class="m-0 text-12.5px leading-relaxed whitespace-pre-wrap">{{ summary }}</p>
    </NAlert>

    <div v-if="canManageLogs" class="mb-10px rd-8px bg-sunken p-10px">
      <NInput
        v-model:value="comment"
        type="textarea"
        :rows="2"
        maxlength="2000"
        placeholder="补充一条进展、沟通结论或遇到的情况（Ctrl+Enter 提交）"
        @keyup.ctrl.enter="addComment"
      />
      <div class="mt-8px flex justify-end">
        <NButton size="small" type="primary" :loading="submitting" @click="addComment">添加跟进</NButton>
      </div>
    </div>

    <div class="log-scroll max-h-380px overflow-y-auto rd-8px border border-line px-10px py-9px">
      <ItemTimeline :logs="safeLogs" />
    </div>
  </section>
</template>

<style scoped>
.log-scroll {
  scrollbar-color: var(--th-line-strong) transparent;
  scrollbar-width: thin;
}

.log-scroll::-webkit-scrollbar {
  width: 6px;
}

.log-scroll::-webkit-scrollbar-thumb {
  border-radius: 999px;
  background: var(--th-line-strong);
}
</style>
