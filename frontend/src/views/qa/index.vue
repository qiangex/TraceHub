<script setup lang="ts">
import { NButton, NEmpty, NInput, NSpin, NTag } from 'naive-ui'
import { Search, Sparkles } from 'lucide-vue-next'
import { ref } from 'vue'
import type { LocationQueryRaw } from 'vue-router'
import { useRouter } from 'vue-router'

import PageHeader from '@/components/common/page-header/index.vue'
import ItemRow from '@/components/custom/item-row/index.vue'
import { useLoading } from '@/hooks/common/use-loading'
import { askAi } from '@/service/api'
import type { AskAnswer } from '@/typings/api'
import { message } from '@/utils/feedback'

defineOptions({ name: 'ask' })

/**
 * 智能问答。
 *
 * 回答旁边永远跟着"我按什么条件查的"和支撑记录 —— 这样答案可以被核对，
 * 而不是只能选择相信。点"在台账里查看"还能直接把条件带到记录台账。
 */
const EXAMPLE_QUESTIONS = [
  '测试项目还有哪些没闭环的问题',
  '今天到期的记录',
  '有哪些已经超期的',
  '管理员负责的记录',
  '最近 7 天提的需求',
]

const router = useRouter()
const { loading: asking, withLoading } = useLoading()

const question = ref('')
const answer = ref<AskAnswer | null>(null)

async function ask(text?: string) {
  const value = (text ?? question.value).trim()
  if (!value) {
    message()?.warning('先输入一个问题')
    return
  }

  question.value = value
  await withLoading(async () => {
    answer.value = await askAi(value)
  })
}

/** 把后端的查询条件原样搬到台账，问答和台账的口径必然一致。 */
function viewInLedger() {
  if (!answer.value) return
  router.push({ name: 'ledger', query: answer.value.query as LocationQueryRaw })
}
</script>

<template>
  <div class="page">
    <PageHeader title="智能问答" subtitle="用一句话问，回答会附上检索条件和支撑记录" />

    <div class="card-pad mb-4">
      <NInput
        v-model:value="question"
        type="textarea"
        :rows="2"
        maxlength="500"
        placeholder="例如：上周客户 A 项目提的那些问题处理完了吗"
        @keyup.ctrl.enter="ask()"
      />
      <div class="mt-3 flex items-center gap-3">
        <NButton type="primary" :loading="asking" @click="ask()">
          <template #icon><Sparkles :size="15" /></template>
          提问
        </NButton>
        <span class="text-xs text-muted">Ctrl + Enter 快速提交</span>
      </div>

      <div class="mt-3.5 flex flex-wrap gap-2 border-t border-line pt-3.5">
        <button
          v-for="example in EXAMPLE_QUESTIONS"
          :key="example"
          type="button"
          class="cursor-pointer rounded-full border border-line px-3 py-1 text-xs text-ink-soft transition-colors hover:border-accent hover:text-accent"
          @click="ask(example)"
        >
          {{ example }}
        </button>
      </div>
    </div>

    <NSpin :show="asking">
      <template v-if="answer">
        <section class="card mb-4 overflow-hidden">
          <header class="flex flex-wrap items-center gap-2 border-b border-line px-5 py-3">
            <NTag size="small" :bordered="false" type="info">
              {{ answer.source === 'llm' ? '大模型回答' : '规则回答' }}
            </NTag>
            <span class="text-[13px] text-muted">命中 {{ answer.total }} 条</span>
            <NButton v-if="answer.total" class="ml-auto" size="small" quaternary @click="viewInLedger">
              <template #icon><Search :size="14" /></template>
              在台账里查看这批结果
            </NButton>
          </header>

          <div class="px-5 py-4">
            <p class="m-0 text-sm leading-relaxed whitespace-pre-wrap">{{ answer.answer }}</p>

            <div v-if="answer.conditions.length" class="mt-4 border-t border-line pt-3.5">
              <span class="mr-2 text-xs text-muted">检索条件</span>
              <span
                v-for="condition in answer.conditions"
                :key="condition"
                class="mr-1.5 inline-block rounded bg-sunken px-2 text-xs leading-[19px] text-ink-soft"
              >
                {{ condition }}
              </span>
            </div>
          </div>
        </section>

        <section v-if="answer.items.length" class="card overflow-hidden">
          <header class="border-b border-line px-5 py-3">
            <strong class="text-[13px] text-ink">支撑记录</strong>
          </header>
          <div class="py-1.5">
            <ItemRow v-for="item in answer.items" :key="item.id" :item="item" />
          </div>
        </section>
      </template>

      <NEmpty v-else class="py-16" description="提一个问题，比如「测试项目还有哪些没闭环的问题」" />
    </NSpin>
  </div>
</template>
