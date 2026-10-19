<script setup lang="ts">
import { computed, nextTick, ref } from 'vue';
import { useRouter } from 'vue-router';
import { useLoading } from '@sa/hooks';
import { askAi } from '@/service/api';
import QaRecordItem from './modules/qa-record-item.vue';
import RecordDrawer from './modules/record-drawer.vue';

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
const answerPanel = ref<HTMLElement | null>(null);
const recordVisible = ref(false);
const recordId = ref<number | null>(null);
const sourceLabel = computed(() => (answer.value?.source === 'llm' ? '大模型增强' : '规则检索'));
const canAsk = computed(() => Boolean(question.value.trim()) && !asking.value);
const compact = computed(() => asking.value || Boolean(answer.value));

async function ask(text?: string) {
  const value = (text ?? question.value).trim();

  if (!value) {
    window.$message?.warning('先输入一个问题');
    return;
  }

  question.value = value;
  startLoading();
  try {
    const { data, error } = await askAi(value);
    if (error) return;

    answer.value = data ?? null;
    await nextTick();

    if (window.matchMedia('(max-width: 767px)').matches) {
      answerPanel.value?.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }
  } finally {
    endLoading();
  }
}

function viewInLedger() {
  if (!answer.value) return;

  router.push({ name: 'records_ledger', query: answer.value.query as Record<string, string> });
}

function backToHome() {
  if (asking.value) return;

  answer.value = null;
  question.value = '';

  if (window.matchMedia('(max-width: 767px)').matches) {
    nextTick(() => {
      document.querySelector('.qa-search-header')?.scrollIntoView({ behavior: 'smooth', block: 'start' });
    });
  }
}

function openRecord(item: Api.Item.ListItem) {
  recordId.value = item.id;
  recordVisible.value = true;
}
</script>

<template>
  <div class="qa-page flex min-h-0 w-full flex-1">
    <div
      class="qa-shell flex min-h-0 min-w-0 w-full flex-1 flex-col"
      :class="{ 'qa-shell--compact': compact }"
    >
      <header class="qa-search-header" :class="compact ? 'qa-search-header--compact' : 'qa-search-header--idle'">
        <div class="qa-search-header__inner" :class="{ 'qa-search-header__inner--compact': compact }">
          <template v-if="!compact">
            <div class="qa-idle-brand">
              <h1>问一句，找到台账里的答案</h1>
              <p>用自然语言描述你要找的记录，答案会附带检索依据。</p>
            </div>
          </template>

          <NButton
            v-else
            class="qa-back-button"
            size="small"
            quaternary
            title="返回检索主页"
            aria-label="返回检索主页"
            :disabled="asking"
            @click="backToHome"
          >
            <template #icon><SvgIcon icon="mdi:arrow-left" /></template>
            <span class="qa-back-label">返回检索主页</span>
          </NButton>

          <div class="qa-search-bar" :class="{ 'qa-search-bar--compact': compact }">
            <SvgIcon class="qa-search-bar__icon" icon="mdi:magnify" />
            <NInput
              v-model:value="question"
              class="qa-search-input"
              :bordered="false"
              maxlength="500"
              placeholder="例如：上周客户 A 项目提的那些问题处理完了吗"
              @keyup.enter="ask()"
            />
            <NButton type="primary" class="qa-search-button" :disabled="!canAsk" :loading="asking" @click="ask()">
              开始检索
            </NButton>
          </div>

          <template v-if="!compact">
            <div class="qa-suggestions">
              <span class="qa-suggestions__label">试试这样问</span>
              <div class="qa-suggestions__list">
                <button
                  v-for="example in EXAMPLE_QUESTIONS"
                  :key="example"
                  type="button"
                  class="qa-suggestion"
                  @click="ask(example)"
                >
                  {{ example }}
                  <SvgIcon icon="mdi:arrow-top-right" />
                </button>
              </div>
            </div>

            <p class="qa-trust-note">
              <SvgIcon icon="mdi:shield-check-outline" />
              答案会同步展示检索条件和支撑记录，可回到台账逐条核对
            </p>
          </template>
        </div>
      </header>

      <section v-if="compact" ref="answerPanel" class="qa-content">
        <div v-if="asking && !answer" class="qa-loading-state">
          <div class="qa-loading-mark">
            <NSpin :size="30" />
          </div>
          <h2>正在检索台账</h2>
          <p>解析问题、查找匹配记录并整理回答。</p>
        </div>

        <div v-else-if="answer" class="qa-thread">
          <div v-if="asking" class="qa-refreshing">
            <NSpin :size="14" />
            正在重新检索
          </div>

          <div class="qa-result-card">
            <header class="qa-result-bar">
              <div class="qa-result-bar__main">
                <strong>检索结果</strong>
                <span class="qa-result-query">“{{ question }}”</span>
                <span class="qa-result-sep" />
                <span class="qa-result-source">
                  <i />
                  {{ sourceLabel }}
                </span>
                <span class="qa-result-sep" />
                <span class="qa-result-count">命中 {{ answer.total }} 条</span>
              </div>

              <NButton v-if="answer.total" size="small" type="primary" secondary @click="viewInLedger">
                <template #icon><SvgIcon icon="mdi:table-search" /></template>
                在台账中核对
              </NButton>
            </header>

            <section class="qa-answer">
              <div class="qa-answer__body">
                <MarkdownBlock :source="answer.answer" />
              </div>

              <div v-if="answer.conditions.length" class="qa-conditions">
                <span class="qa-conditions__label">
                  <SvgIcon icon="mdi:filter-variant" />
                  本次检索依据
                </span>
                <div class="qa-conditions__items">
                  <span v-for="condition in answer.conditions" :key="condition">{{ condition }}</span>
                </div>
              </div>
            </section>

            <section v-if="answer.items.length" class="qa-records">
              <header class="qa-records__header">
                <div>
                  <span class="qa-records__icon"><SvgIcon icon="mdi:file-search-outline" /></span>
                  <p>
                    <strong>支撑记录</strong>
                    <span>点击记录可在抽屉中查看详情</span>
                  </p>
                </div>
                <span class="qa-records__count">展示 {{ answer.items.length }} / {{ answer.total }} 条</span>
              </header>
              <div class="qa-record-list">
                <QaRecordItem
                  v-for="item in answer.items"
                  :key="item.id"
                  :item="item"
                  @open="openRecord"
                />
              </div>
            </section>
          </div>
        </div>
      </section>
    </div>

    <RecordDrawer v-model:visible="recordVisible" :item-id="recordId" />
  </div>
</template>

<style src="./modules/qa-theme.css"></style>
