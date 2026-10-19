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

<style scoped>
.qa-page {
  padding: 0;
  background: transparent;
  --qa-ink: #10213a;
  --qa-ink-soft: #43536a;
  --qa-muted: #75859a;
  --qa-line: #e2e9f2;
  --qa-canvas: #f5f8fc;
  --qa-idle-bg:
    radial-gradient(760px 420px at 50% -12%, rgb(37 99 235 / 0.05), transparent 70%),
    linear-gradient(180deg, #f8fafc 0%, #f5f8fc 100%);
  --qa-content-bg: linear-gradient(180deg, #f5f8fc 0%, #f7f9fc 100%);
  --qa-card-bg: #ffffff;
  --qa-card-shadow: 0 1px 2px rgb(15 27 45 / 0.04), 0 20px 42px -32px rgb(15 27 45 / 0.42);
  --qa-accent: #2563eb;
  --qa-accent-soft: #eaf2ff;
  --qa-accent-line: #cfe0fb;
  --qa-hover: #f4f8ff;
  --qa-success: #0f8a72;
}

.dark .qa-page {
  --qa-ink: #edf3fb;
  --qa-ink-soft: #c7d3e2;
  --qa-muted: #91a0b4;
  --qa-line: #313a47;
  --qa-canvas: #121212;
  --qa-idle-bg: linear-gradient(180deg, #171717 0%, #121212 100%);
  --qa-content-bg: linear-gradient(180deg, #171c24 0%, #151a21 100%);
  --qa-card-bg: #1e252f;
  --qa-card-shadow: 0 1px 2px rgb(0 0 0 / 0.35), 0 20px 42px -32px rgb(0 0 0 / 0.8);
  --qa-accent: #60a5fa;
  --qa-accent-soft: rgb(96 165 250 / 0.12);
  --qa-accent-line: rgb(96 165 250 / 0.24);
  --qa-hover: #242c37;
  --qa-success: #2dd4bf;
}

.qa-shell {
  position: relative;
  background-color: var(--qa-canvas);
  background-image: var(--qa-idle-bg);
  transition: background 180ms ease;
}

.qa-shell--compact {
  background-image: var(--qa-content-bg);
}

.qa-search-header {
  position: relative;
  z-index: 1;
  flex: 0 0 auto;
  background: transparent;
}

.qa-search-header--idle {
  display: flex;
  min-height: 0;
  flex: 1;
  align-items: center;
  justify-content: center;
  overflow-y: auto;
  padding: 44px 32px;
}

.qa-search-header--compact {
  padding: 12px 24px;
  border-bottom: 1px solid var(--qa-line);
  background: transparent;
}

.qa-search-header__inner {
  width: 100%;
  max-width: 780px;
  text-align: center;
  animation: qa-rise 300ms ease-out both;
}

.qa-search-header__inner--compact {
  display: flex;
  max-width: 1072px;
  align-items: center;
  gap: 18px;
  margin: 0;
  text-align: left;
}

.qa-idle-brand {
  display: flex;
  align-items: center;
  flex-direction: column;
}

.qa-idle-brand h1 {
  margin: 0;
  color: var(--qa-ink);
  font-size: 32px;
  font-weight: 650;
  letter-spacing: -0.035em;
  line-height: 1.3;
}

.qa-idle-brand p {
  margin: 9px 0 0;
  color: var(--qa-muted);
  font-size: 14px;
  line-height: 1.7;
}

.qa-back-button {
  flex: 0 0 auto;
}

.qa-back-button :deep(.n-button__content) {
  gap: 4px;
  font-size: 12px;
}

.qa-search-bar {
  display: flex;
  min-width: 0;
  align-items: center;
  gap: 8px;
  margin-top: 28px;
  padding: 6px 6px 6px 16px;
  border: 1px solid var(--qa-line);
  border-radius: 16px;
  background: var(--qa-card-bg);
  box-shadow: 0 2px 4px rgb(15 27 45 / 0.03), 0 18px 40px -30px rgb(15 27 45 / 0.46);
  transition:
    border-color 160ms ease,
    box-shadow 160ms ease;
}

.qa-search-bar:focus-within {
  border-color: var(--qa-accent-line);
  box-shadow: 0 0 0 4px var(--qa-accent-soft), 0 18px 40px -30px rgb(15 27 45 / 0.46);
}

.qa-search-bar--compact {
  min-width: 0;
  flex: 1;
  margin-top: 0;
  padding: 4px 4px 4px 13px;
  border-radius: 12px;
  box-shadow: 0 1px 2px rgb(15 27 45 / 0.03);
}

.qa-search-bar__icon {
  flex: 0 0 auto;
  color: var(--qa-muted);
  font-size: 19px;
}

.qa-search-input {
  min-width: 0;
  flex: 1;
}

.qa-search-input :deep(.n-input),
.qa-search-input :deep(.n-input__border),
.qa-search-input :deep(.n-input__state-border) {
  background: transparent;
}

.qa-search-input :deep(.n-input__input-el) {
  height: 32px;
  padding: 0 2px;
  color: var(--qa-ink);
  font-size: 15px;
  text-align: left;
}

.qa-search-input :deep(.n-input__placeholder) {
  padding: 0 2px;
  color: var(--qa-muted);
  text-align: left;
}

.qa-search-bar--compact .qa-search-input :deep(.n-input__input-el) {
  height: 28px;
  font-size: 14px;
}

.qa-search-button {
  min-width: 100px;
  flex: 0 0 auto;
}

.qa-search-bar--compact .qa-search-button {
  min-width: 92px;
}

.qa-suggestions {
  margin-top: 16px;
}

.qa-suggestions__label {
  color: var(--qa-muted);
  font-size: 12px;
}

.qa-suggestions__list {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 7px;
  margin-top: 8px;
}

.qa-suggestion {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 6px 10px;
  border: 1px solid var(--qa-line);
  border-radius: 999px;
  background: var(--qa-card-bg);
  color: var(--qa-ink-soft);
  font-size: 13px;
  cursor: pointer;
  transition:
    border-color 150ms ease,
    background-color 150ms ease,
    color 150ms ease;
}

.qa-suggestion:hover {
  border-color: var(--qa-accent-line);
  background: var(--qa-accent-soft);
  color: var(--qa-accent);
}

.qa-suggestion :deep(svg) {
  opacity: 0.45;
}

.qa-trust-note {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  margin: 18px 0 0;
  color: var(--qa-muted);
  font-size: 12px;
}

.qa-content {
  position: relative;
  z-index: 1;
  min-height: 0;
  flex: 1;
  overflow-y: auto;
  background: transparent;
}

.qa-loading-state {
  display: flex;
  min-height: 100%;
  align-items: center;
  justify-content: center;
  flex-direction: column;
  padding: 40px 24px;
  text-align: center;
  animation: qa-fade 260ms ease-out both;
}

.qa-loading-mark {
  display: grid;
  width: 64px;
  height: 64px;
  place-items: center;
  border: 1px solid var(--qa-accent-line);
  border-radius: 19px;
  background: var(--qa-card-bg);
  box-shadow: var(--qa-card-shadow);
}

.qa-loading-state h2 {
  margin: 17px 0 0;
  color: var(--qa-ink);
  font-size: 19px;
  font-weight: 650;
}

.qa-loading-state p {
  margin: 7px 0 0;
  color: var(--qa-muted);
  font-size: 13px;
}

.qa-thread {
  display: flex;
  width: 100%;
  max-width: 1040px;
  min-height: 100%;
  flex-direction: column;
  gap: 12px;
  margin: 0 auto;
  padding: 20px 24px 32px;
}

.qa-refreshing {
  position: sticky;
  top: 0;
  z-index: 2;
  display: inline-flex;
  align-self: flex-end;
  align-items: center;
  gap: 7px;
  padding: 6px 10px;
  border: 1px solid var(--qa-line);
  border-radius: 999px;
  background: var(--qa-card-bg);
  box-shadow: 0 8px 24px -20px rgb(15 27 45 / 0.5);
  color: var(--qa-muted);
  font-size: 12px;
}

.qa-result-bar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 10px 14px;
  padding: 14px 22px;
  border-bottom: 1px solid var(--qa-line);
}

.qa-result-bar__main {
  display: flex;
  min-width: 0;
  flex: 1;
  flex-wrap: wrap;
  align-items: baseline;
  gap: 6px 9px;
}

.qa-result-bar__main strong {
  color: var(--qa-ink);
  font-size: 15px;
  font-weight: 600;
}

.qa-result-query {
  min-width: 0;
  max-width: 100%;
  overflow: hidden;
  color: var(--qa-ink-soft);
  font-size: 13px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.qa-result-sep {
  width: 3px;
  height: 3px;
  border-radius: 50%;
  background: currentColor;
  opacity: 0.45;
}

.qa-result-source {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  color: var(--qa-muted);
  font-size: 12px;
}

.qa-result-source i {
  width: 5px;
  height: 5px;
  border-radius: 50%;
  background: var(--qa-success);
}

.qa-result-count {
  color: var(--qa-muted);
  font-size: 12px;
}

.qa-result-card {
  overflow: hidden;
  border: 1px solid var(--qa-line);
  border-radius: 12px;
  background: var(--qa-card-bg);
  box-shadow: 0 1px 2px rgb(15 27 45 / 0.03), 0 12px 28px -26px rgb(15 27 45 / 0.32);
  animation: qa-rise 300ms ease-out both;
}

.qa-answer__body {
  padding: 20px 22px 21px;
}

.qa-answer__body :deep(.md-body) {
  color: var(--qa-ink-soft);
  font-size: 14px;
  line-height: 1.85;
}

.qa-conditions {
  display: flex;
  align-items: flex-start;
  gap: 11px;
  padding: 12px 22px 13px;
  border-top: 1px solid var(--qa-line);
  background: var(--qa-content-bg);
}

.qa-conditions__label {
  display: inline-flex;
  flex: 0 0 auto;
  align-items: center;
  gap: 5px;
  padding-top: 3px;
  color: var(--qa-muted);
  font-size: 12px;
}

.qa-conditions__items {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.qa-conditions__items span {
  padding: 3px 8px;
  border: 1px solid var(--qa-line);
  border-radius: 6px;
  background: var(--qa-card-bg);
  color: var(--qa-ink-soft);
  font-size: 12px;
  line-height: 20px;
}

.qa-records {
  min-width: 0;
  border-top: 1px solid var(--qa-line);
}

.qa-records__header {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 10px;
  padding: 14px 22px;
  border-bottom: 1px solid var(--qa-line);
}

.qa-records__header > div {
  display: flex;
  min-width: 0;
  align-items: center;
  gap: 9px;
}

.qa-records__icon {
  display: grid;
  width: 28px;
  height: 28px;
  flex: 0 0 28px;
  place-items: center;
  border-radius: 8px;
  background: var(--qa-accent-soft);
  color: var(--qa-accent);
  font-size: 15px;
}

.qa-records__header p {
  margin: 0;
}

.qa-records__header strong,
.qa-records__header p span {
  display: block;
}

.qa-records__header strong {
  color: var(--qa-ink);
  font-size: 14px;
  font-weight: 600;
}

.qa-records__header p span {
  margin-top: 1px;
  color: var(--qa-muted);
  font-size: 12px;
}

.qa-records__count {
  margin-left: auto;
  color: var(--qa-muted);
  font-size: 12px;
}

.qa-record-list > :deep(*) + * {
  border-top: 1px solid var(--qa-line);
}

.qa-record-list :deep(.qa-record-item) {
  padding: 14px 22px;
}

@keyframes qa-rise {
  from {
    opacity: 0;
    transform: translateY(8px);
  }

  to {
    opacity: 1;
    transform: translateY(0);
  }
}

@keyframes qa-fade {
  from {
    opacity: 0;
  }

  to {
    opacity: 1;
  }
}

@media (max-width: 767px) {
  .qa-page {
    flex: 1 0 auto;
  }

  .qa-shell {
    min-height: calc(100vh - 144px);
    flex: 1 0 auto;
  }

  .qa-search-header--idle {
    padding: 34px 16px 28px;
  }

  .qa-idle-brand h1 {
    font-size: 26px;
    letter-spacing: -0.025em;
  }

  .qa-idle-brand p {
    max-width: 320px;
    font-size: 13px;
  }

  .qa-search-bar {
    gap: 6px;
    margin-top: 23px;
    padding: 5px 5px 5px 12px;
    border-radius: 14px;
  }

  .qa-search-bar__icon {
    font-size: 17px;
  }

  .qa-search-input :deep(.n-input__input-el) {
    height: 30px;
    font-size: 14px;
  }

  .qa-search-button {
    min-width: 88px;
  }

  .qa-suggestions__list {
    justify-content: flex-start;
  }

  .qa-suggestion {
    font-size: 12.5px;
  }

  .qa-trust-note {
    align-items: flex-start;
    text-align: left;
  }

  .qa-search-header--compact {
    padding: 10px 12px;
  }

  .qa-search-header__inner--compact {
    gap: 8px;
  }

  .qa-back-label {
    display: none;
  }

  .qa-back-button {
    width: 30px;
    padding: 0;
  }

  .qa-search-bar--compact {
    padding: 4px 4px 4px 11px;
  }

  .qa-search-button {
    min-width: 84px;
  }

  .qa-content {
    min-height: 480px;
    overflow: visible;
  }

  .qa-thread {
    gap: 10px;
    padding: 14px 12px 24px;
  }

  .qa-result-bar {
    align-items: flex-start;
    padding: 12px 14px;
  }

  .qa-result-query {
    white-space: normal;
  }

  .qa-answer__body {
    padding: 15px 14px 16px;
  }

  .qa-conditions {
    flex-direction: column;
    gap: 7px;
    padding: 11px 14px 12px;
  }

  .qa-records__header {
    padding: 12px 14px;
  }

  .qa-record-list :deep(.qa-record-item) {
    padding: 12px 14px;
  }
}

@media (prefers-reduced-motion: reduce) {
  .qa-search-header__inner,
  .qa-loading-state,
  .qa-result-card {
    animation: none;
  }
}
</style>
