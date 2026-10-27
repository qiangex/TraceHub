<script setup lang="ts">
import { ref, watch } from 'vue';
import { testAiProviderChat, testAiProviderConnection } from '@/service/api';
import { formatDateTime } from '@/utils/common';

defineOptions({
  name: 'ProviderTestDialog'
});

const props = defineProps<{
  provider?: Api.Ai.Provider | null;
  mode: 'connection' | 'chat';
}>();
const visible = defineModel<boolean>('visible', { required: true });
const emit = defineEmits<{ completed: [] }>();

const testing = ref(false);
const result = ref<Api.Ai.ProviderTestResult | null>(null);
const errorMessage = ref('');

watch(visible, open => {
  if (!open) return;
  result.value = null;
  errorMessage.value = '';
  void runTest();
});

async function runTest() {
  if (!props.provider) return;
  testing.value = true;
  errorMessage.value = '';
  try {
    const response =
      props.mode === 'connection'
        ? await testAiProviderConnection(props.provider.id)
        : await testAiProviderChat(props.provider.id, props.provider.current_model);
    if (response.error) {
      // 请求拦截器已经弹出后端 detail，这里只保留本地兜底，避免重复提示。
      errorMessage.value = '测试失败，请检查模型服务地址、密钥和当前模型。';
      return;
    }
    result.value = response.data;
  } finally {
    testing.value = false;
    emit('completed');
  }
}
</script>

<template>
  <NModal
    v-model:show="visible"
    preset="card"
    content-scrollable
    :title="mode === 'connection' ? '测试连接' : '测试对话'"
    style="width: min(560px, calc(100vw - 32px)); max-height: calc(100vh - 32px)"
  >
    <div class="flex flex-col gap-12px">
      <div class="flex items-center justify-between gap-12px">
        <div class="min-w-0">
          <span class="block truncate text-13px font-500 text-ink">{{ provider?.name }}</span>
          <span class="block truncate font-mono text-11px text-muted">{{ provider?.current_model || '未选择模型' }}</span>
        </div>
        <NButton size="small" :loading="testing" @click="runTest">
          <template #icon><SvgIcon icon="mdi:refresh" /></template>
          重新测试
        </NButton>
      </div>

      <NAlert v-if="errorMessage" type="error" :bordered="false">{{ errorMessage }}</NAlert>

      <template v-else-if="result">
        <NAlert :type="result.success ? 'success' : 'error'" :bordered="false">
          {{ result.message }}
        </NAlert>
        <dl class="m-0 grid grid-cols-[92px_1fr] gap-x-12px gap-y-8px text-12px">
          <dt class="text-muted">模型</dt>
          <dd class="m-0 font-mono">{{ result.model }}</dd>
          <dt class="text-muted">耗时</dt>
          <dd class="m-0 tabular-nums">{{ result.latency_ms }} ms</dd>
          <dt class="text-muted">Token</dt>
          <dd class="m-0 tabular-nums">
            输入 {{ result.input_tokens }} / 输出 {{ result.output_tokens }} / 合计 {{ result.total_tokens }}
          </dd>
          <dt class="text-muted">测试时间</dt>
          <dd class="m-0 tabular-nums">{{ formatDateTime(result.tested_at) }}</dd>
        </dl>
        <div v-if="result.reply" class="rd-8px bg-sunken px-12px py-10px">
          <div class="mb-4px text-11px text-muted">模型回复</div>
          <p class="m-0 text-13px leading-relaxed whitespace-pre-wrap break-words">{{ result.reply }}</p>
        </div>
      </template>

      <div v-else-if="testing" class="py-20px text-center text-12px text-muted">正在测试...</div>
    </div>

    <template #footer>
      <div class="flex justify-end">
        <NButton @click="visible = false">关闭</NButton>
      </div>
    </template>
  </NModal>
</template>

<style scoped></style>
