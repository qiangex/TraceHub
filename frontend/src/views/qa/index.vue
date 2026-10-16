<script setup lang="ts">
import { ref } from 'vue';
import { useRouter } from 'vue-router';
import { useLoading } from '@sa/hooks';
import { askAi } from '@/service/api';

/**
 * 智能问答。
 *
 * 回答旁边永远跟着"按什么条件查的"和支撑记录——这样答案可以被核对，而不是只能选择相信。
 * 点"在台账里查看"还能直接把条件带到记录台账。
 */
const EXAMPLE_QUESTIONS = [
  '测试项目还有哪些没闭环的问题',
  '今天到期的记录',
  '有哪些已经超期的',
  '管理员负责的记录',
  '最近 7 天提的需求'
];

const router = useRouter();
const { loading: asking, startLoading, endLoading } = useLoading();

const question = ref('');
const answer = ref<Api.Ai.AskAnswer | null>(null);

async function ask(text?: string) {
  const value = (text ?? question.value).trim();

  if (!value) {
    window.$message?.warning('先输入一个问题');
    return;
  }

  question.value = value;
  startLoading();
  try {
    const { data } = await askAi(value);
    answer.value = data ?? null;
  } finally {
    endLoading();
  }
}

/** 把后端的查询条件原样搬到台账，问答与台账的口径必然一致。 */
function viewInLedger() {
  if (!answer.value) return;

  router.push({ name: 'records_ledger', query: answer.value.query as Record<string, string> });
}
</script>

<template>
  <!-- 没提问时整块垂直居中，像一个搜索页；出结果后收成顶部一条，把地方让给答案 -->
  <div class="h-full flex flex-col" :class="!answer && 'justify-center'">
    <div v-if="!answer" class="mx-auto w-full max-w-720px">
      <h2 class="mt-0 mb-6px text-center text-17px font-600 text-ink">问一句试试</h2>
      <p class="mt-0 mb-16px text-center text-13px text-muted">回答会附上检索条件和支撑记录，可以逐条核对</p>
    </div>

    <div class="card-pad" :class="answer ? 'mb-16px' : 'mx-auto w-full max-w-720px'">
      <NInput
        v-model:value="question"
        type="textarea"
        :autosize="{ minRows: 2, maxRows: 5 }"
        maxlength="500"
        placeholder="例如：上周客户 A 项目提的那些问题处理完了吗"
        @keyup.ctrl.enter="ask()"
      />
      <div class="mt-12px flex items-center gap-12px">
        <NButton type="primary" :loading="asking" @click="ask()">
          <template #icon><SvgIcon icon="mdi:creation-outline" /></template>
          提问
        </NButton>
        <span class="text-12px text-muted">Ctrl + Enter 快速提交</span>
      </div>

      <div class="mt-14px flex flex-wrap gap-8px border-t border-line pt-14px">
        <button
          v-for="example in EXAMPLE_QUESTIONS"
          :key="example"
          type="button"
          class="cursor-pointer rd-full border border-line px-12px py-4px text-12px text-ink-soft transition-colors hover:border-primary hover:text-primary"
          @click="ask(example)"
        >
          {{ example }}
        </button>
      </div>
    </div>

    <!-- 首次提问时还没有答案，给一条占位，避免只转圈不显示东西 -->
    <div v-if="asking && !answer" class="card-pad text-center text-13px text-muted">正在检索…</div>

    <NSpin v-else-if="answer" :show="asking">
      <template v-if="answer">
        <section class="card mb-16px overflow-hidden">
          <header class="flex flex-wrap items-center gap-8px border-b border-line px-20px py-12px">
            <NTag size="small" :bordered="false" type="info">
              {{ answer.source === 'llm' ? '大模型回答' : '规则回答' }}
            </NTag>
            <span class="text-13px text-muted">命中 {{ answer.total }} 条</span>
            <NButton v-if="answer.total" class="ml-auto" size="small" quaternary @click="viewInLedger">
              <template #icon><SvgIcon icon="mdi:magnify" /></template>
              在台账里查看这批结果
            </NButton>
          </header>

          <div class="px-20px py-16px">
            <p class="m-0 text-14px leading-relaxed whitespace-pre-wrap">{{ answer.answer }}</p>

            <div v-if="answer.conditions.length" class="mt-16px border-t border-line pt-14px">
              <span class="mr-8px text-12px text-muted">检索条件</span>
              <span
                v-for="condition in answer.conditions"
                :key="condition"
                class="mr-6px inline-block rd bg-sunken px-8px text-12px leading-19px text-ink-soft"
              >
                {{ condition }}
              </span>
            </div>
          </div>
        </section>

        <section v-if="answer.items.length" class="card overflow-hidden">
          <header class="border-b border-line px-20px py-12px">
            <strong class="text-13px text-ink">支撑记录</strong>
          </header>
          <div class="py-6px">
            <ItemRow v-for="item in answer.items" :key="item.id" :item="item" />
          </div>
        </section>
      </template>
    </NSpin>
  </div>
</template>

<style scoped></style>
