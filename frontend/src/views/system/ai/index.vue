<script setup lang="ts">
import { computed, onMounted, ref } from 'vue';
import { fetchAiStatus } from '@/service/api';

/**
 * AI 能力：大模型接入状态与降级说明。
 *
 * 未配置模型时系统照样能用（快速记录、查重、摘要、周报都有内置规则兜底），
 * 所以这里是只读信息 + 一段接入指引，不做配置表单。
 */
const status = ref<Api.Ai.Status | null>(null);

const enabledLabel = computed(() => (status.value?.enabled ? '已启用' : '未配置'));

const ENV_SAMPLE = `AI_PROVIDER=openai
AI_BASE_URL=https://api.openai.com/v1
AI_API_KEY=你的密钥
AI_MODEL=gpt-4o-mini`;

async function load() {
  const { data } = await fetchAiStatus();
  status.value = data ?? null;
}

onMounted(load);
</script>

<template>
  <div class="flex flex-col">
    <PageHeader />

    <div class="card-pad max-w-680px">
      <dl class="m-0 grid grid-cols-[88px_1fr] gap-x-16px gap-y-10px text-13px">
        <dt class="text-muted">大模型</dt>
        <dd class="m-0">
          <span
            class="rd px-8px text-12px leading-19px"
            :class="status?.enabled ? 'bg-ok-soft text-ok' : 'bg-sunken text-muted'"
          >
            {{ enabledLabel }}
          </span>
        </dd>
        <dt class="text-muted">服务商</dt>
        <dd class="m-0 font-mono text-12px">{{ status?.provider ?? '-' }}</dd>
        <dt class="text-muted">模型</dt>
        <dd class="m-0 font-mono text-12px">{{ status?.model ?? '-' }}</dd>
        <dt class="text-muted">降级能力</dt>
        <dd class="m-0">{{ status?.fallback ?? '-' }}</dd>
      </dl>

      <NAlert class="mt-20px" type="info" :bordered="false" title="怎么接入大模型">
        <p class="my-4px text-13px leading-relaxed">
          不配置也能用：快速记录、查重、摘要、周报都有内置规则兜底，只是不调用大模型。
        </p>
        <p class="my-4px text-13px leading-relaxed">
          要启用大模型，在后端
          <code>.env</code>
          里设置以下内容后重启服务：
        </p>
        <pre
          class="my-8px overflow-x-auto rd-8px bg-sunken px-12px py-10px text-12px leading-relaxed whitespace-pre-wrap break-all"
        >{{ ENV_SAMPLE }}</pre>
        <p class="my-4px text-12px text-muted">
          只要服务商兼容 OpenAI 的 /chat/completions 接口（通义、DeepSeek、Ollama、vLLM 等），改 AI_BASE_URL 即可。
        </p>
      </NAlert>
    </div>
  </div>
</template>

<style scoped></style>
