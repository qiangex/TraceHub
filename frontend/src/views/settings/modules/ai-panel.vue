<script setup lang="ts">
import { NAlert } from 'naive-ui'
import { onMounted, ref } from 'vue'

import { useLoading } from '@/hooks/common/use-loading'
import { fetchAiStatus } from '@/service/api'
import type { AiStatus } from '@/typings/api'

const { withLoading } = useLoading()
const status = ref<AiStatus | null>(null)

async function load() {
  await withLoading(async () => {
    status.value = await fetchAiStatus()
  })
}

onMounted(load)
</script>

<template>
  <div class="card-pad max-w-[680px]">
    <dl class="m-0 grid grid-cols-[88px_1fr] gap-x-4 gap-y-2.5 text-[13px]">
      <dt class="text-muted">大模型</dt>
      <dd class="m-0">
        <span
          class="rounded px-2 text-xs leading-[19px]"
          :class="status?.enabled ? 'bg-ok-soft text-ok' : 'bg-sunken text-muted'"
        >
          {{ status?.enabled ? '已启用' : '未配置' }}
        </span>
      </dd>
      <dt class="text-muted">服务商</dt>
      <dd class="m-0 font-mono text-xs">{{ status?.provider ?? '-' }}</dd>
      <dt class="text-muted">模型</dt>
      <dd class="m-0 font-mono text-xs">{{ status?.model ?? '-' }}</dd>
      <dt class="text-muted">降级能力</dt>
      <dd class="m-0">{{ status?.fallback ?? '-' }}</dd>
    </dl>

    <NAlert class="mt-5" type="info" :bordered="false" title="怎么接入大模型">
      <p class="my-1 text-[13px] leading-relaxed">
        不配置也能用：快速记录、查重、摘要、周报都有内置规则兜底，只是不调用大模型。
      </p>
      <p class="my-1 text-[13px] leading-relaxed">
        要启用大模型，在后端 <code>.env</code> 里设置以下内容后重启服务：
      </p>
      <pre class="my-2 rounded-lg bg-sunken px-3 py-2.5 text-xs leading-relaxed">AI_PROVIDER=openai
AI_BASE_URL=https://api.openai.com/v1
AI_API_KEY=你的密钥
AI_MODEL=gpt-4o-mini</pre>
      <p class="my-1 text-xs text-muted">
        只要服务商兼容 OpenAI 的 /chat/completions 接口（通义、DeepSeek、Ollama、vLLM 等），改 AI_BASE_URL 即可。
      </p>
    </NAlert>
  </div>
</template>
