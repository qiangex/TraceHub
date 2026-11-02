<script setup lang="ts">
import { computed, nextTick, onMounted, ref } from 'vue';
import { useRouter } from 'vue-router';
import { useLoading } from '@sa/hooks';
import type { InputInst } from 'naive-ui';
import { askAi } from '@/service/api';
import QaDocumentItem from './modules/qa-document-item.vue';
import QaRecordItem from './modules/qa-record-item.vue';
import RecordDrawer from './modules/record-drawer.vue';

const EXAMPLE_QUESTIONS = [
  '测试项目还有哪些没闭环的问题',
  '今天到期的记录',
  '有哪些已经超期的',
  '管理员负责的记录',
  '最近 7 天提的需求',
  '找接口规范里的权限校验要求'
];

const RECENT_SEARCHES_KEY = 'tracehub:ledger-search:recent';
const MAX_RECENT_SEARCHES = 5;

const router = useRouter();
const { loading: asking, startLoading, endLoading } = useLoading();

const question = ref('');
const includeHistory = ref(false);
const answeredQuestion = ref('');
const answer = ref<Api.Ai.AskAnswer | null>(null);
const answerPanel = ref<HTMLElement | null>(null);
const questionInput = ref<InputInst | null>(null);
const recordVisible = ref(false);
const recordId = ref<number | null>(null);
const recentQuestions = ref<string[]>([]);
const sourceLabel = computed(() => (answer.value?.source === 'llm' ? '大模型增强' : '规则检索'));
const canAsk = computed(() => Boolean(question.value.trim()) && !asking.value);
const compact = computed(() => asking.value || Boolean(answer.value));

function loadRecentQuestions() {
  try {
    const stored = JSON.parse(localStorage.getItem(RECENT_SEARCHES_KEY) ?? '[]');
    if (Array.isArray(stored)) {
      recentQuestions.value = stored.filter((item): item is string => typeof item === 'string').slice(0, MAX_RECENT_SEARCHES);
    }
  } catch {
    recentQuestions.value = [];
  }
}

function rememberQuestion(value: string) {
  const next = [value, ...recentQuestions.value.filter(item => item !== value)].slice(0, MAX_RECENT_SEARCHES);
  recentQuestions.value = next;

  try {
    localStorage.setItem(RECENT_SEARCHES_KEY, JSON.stringify(next));
  } catch {
    // 浏览器禁用本地存储时，最近检索只在当前页面会话内保留。
  }
}

function clearRecentQuestions() {
  recentQuestions.value = [];

  try {
    localStorage.removeItem(RECENT_SEARCHES_KEY);
  } catch {
    // 本地存储不可用时不阻断检索。
  }
}

async function ask(text?: string) {
  if (asking.value) return;

  const value = (text ?? question.value).trim();

  if (!value) {
    window.$message?.warning('先输入一个问题');
    return;
  }

  question.value = value;
  startLoading();
  try {
    const { data, error } = await askAi(value, 10, includeHistory.value);
    if (error) return;

    answer.value = data ?? null;
    answeredQuestion.value = data ? value : '';
    if (data) rememberQuestion(value);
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
  answeredQuestion.value = '';
  question.value = '';

  if (window.matchMedia('(max-width: 767px)').matches) {
    nextTick(() => {
      document.querySelector('.qa-query-stage')?.scrollIntoView({ behavior: 'smooth', block: 'start' });
    });
  }
}

function openRecord(item: Api.Item.ListItem) {
  recordId.value = item.id;
  recordVisible.value = true;
}

function openDocument(hit: Api.Library.DocumentHit) {
  router.push({
    name: 'library',
    params: { id: hit.document.id },
    query: hit.version?.id ? { version: String(hit.version.id) } : {}
  });
}

function focusQuestion() {
  questionInput.value?.focus();
}

onMounted(loadRecentQuestions);
</script>

<template>
  <div class="qa-page flex min-h-0 w-full flex-1 flex-col">
    <div class="qa-atmosphere" :class="{ 'qa-atmosphere--quiet': compact }" aria-hidden="true" />

    <header class="qa-query-stage" :class="{ 'qa-query-stage--compact': compact }">
      <div class="qa-query-inner">
        <div v-if="!compact" class="qa-query-heading">
          <div class="qa-query-heading__meta">
            <span class="qa-scope-label">检索范围</span>
            <span class="qa-scope-status">
              <i />
              仅检索系统内数据
            </span>
            <NCheckbox v-model:checked="includeHistory" size="small">包含资料历史版本</NCheckbox>
          </div>
          <h1>从一个问题开始</h1>
          <p>描述项目、人员、状态或时间，系统会整理答案并列出可核对的记录。</p>
        </div>
        <div v-else class="qa-query-brand">
          <span class="qa-brand-mark">
            <SvgIcon icon="mdi:database-search-outline" />
          </span>
          <span class="qa-brand-copy">
            <strong>台账检索</strong>
          </span>
          <NButton
            class="qa-back-button"
            size="small"
            quaternary
            title="返回检索主页"
            aria-label="返回检索主页"
            :disabled="asking"
            @click="backToHome"
          >
            <template #icon><SvgIcon icon="mdi:arrow-left" /></template>
            <span class="qa-back-label">返回</span>
          </NButton>
          <NCheckbox v-model:checked="includeHistory" size="small">包含资料历史版本</NCheckbox>
        </div>

        <div class="qa-command-search">
          <SvgIcon class="qa-command-search__icon" icon="mdi:magnify" />
          <NInput
            ref="questionInput"
            v-model:value="question"
            class="qa-command-search__input"
            :bordered="false"
            maxlength="500"
            placeholder="例如：上周客户 A 项目提的那些问题处理完了吗"
            @keyup.enter="ask()"
          />
          <span v-if="!compact" class="qa-command-key"><kbd>Enter</kbd></span>
          <button
            type="button"
            class="qa-command-search__button"
            :disabled="!canAsk"
            :aria-busy="asking"
            @click="ask()"
          >
            <SvgIcon v-if="asking" class="qa-command-search__spinner" icon="mdi:loading" />
            {{ compact ? '检索' : '开始检索' }}
          </button>
        </div>

        <section v-if="!compact" class="qa-starters">
          <div class="qa-starters__head">
            <span>常用问法</span>
            <span>点击直接检索</span>
          </div>
          <div class="qa-starter-grid">
            <button
              v-for="(example, index) in EXAMPLE_QUESTIONS"
              :key="example"
              type="button"
              class="qa-starter"
              @click="ask(example)"
            >
              <span class="qa-starter__index" aria-hidden="true">{{ (index + 1).toString().padStart(2, '0') }}</span>
              <span class="qa-starter__question">{{ example }}</span>
              <SvgIcon class="qa-starter__arrow" icon="mdi:arrow-right" />
            </button>
          </div>
        </section>

        <section v-if="!compact && recentQuestions.length" class="qa-recent">
          <div class="qa-recent__head">
            <span>最近检索</span>
            <button type="button" @click="clearRecentQuestions">清空</button>
          </div>
          <div class="qa-recent__list">
            <button
              v-for="item in recentQuestions"
              :key="item"
              type="button"
              class="qa-recent__item"
              @click="ask(item)"
            >
              <SvgIcon icon="mdi:history" />
              <span>{{ item }}</span>
            </button>
          </div>
        </section>
      </div>
    </header>

    <section v-if="compact" ref="answerPanel" class="qa-results min-h-0 flex-1">
      <div v-if="asking && !answer" class="qa-searching">
        <span class="qa-searching__mark"><NSpin :size="30" /></span>
        <h2>正在检索台账</h2>
        <p>解析问题、查找匹配记录并整理回答。</p>
      </div>

      <div v-else-if="answer" class="qa-result-stream">
        <div class="qa-result-heading">
          <div class="qa-result-heading__main">
            <span class="qa-result-kicker">
              <i />
              检索回答
            </span>
            <h2>“{{ answeredQuestion }}”</h2>
          </div>

          <div class="qa-result-meta">
            <span v-if="asking" class="qa-refreshing">
              <NSpin :size="12" />
              正在更新
            </span>
            <span class="qa-result-meta__item">{{ sourceLabel }}</span>
            <span class="qa-result-meta__divider" aria-hidden="true" />
            <span class="qa-result-meta__item">
              记录
              <strong>{{ answer.total }}</strong>
              条 · 资料
              <strong>{{ answer.document_total }}</strong>
              份
            </span>
            <button v-if="answer.total" type="button" class="qa-ledger-action" @click="viewInLedger">
              <SvgIcon icon="mdi:table-search" />
              在台账中核对
            </button>
          </div>
        </div>

        <article v-if="answer.items.length || answer.documents.length" class="qa-answer-sheet">
          <div class="qa-answer__body">
            <MarkdownBlock :source="answer.answer" />
          </div>

          <footer v-if="answer.conditions.length" class="qa-conditions">
            <span class="qa-conditions__label">
              <SvgIcon icon="mdi:filter-variant" />
              本次检索依据
            </span>
            <div class="qa-conditions__items">
              <span v-for="condition in answer.conditions" :key="condition">{{ condition }}</span>
            </div>
          </footer>
        </article>

        <div v-if="!answer.items.length && !answer.documents.length" class="qa-result-empty">
          <p>没有找到匹配记录或资料，可以调整项目、人员、状态或时间后再试。</p>
          <button type="button" @click="focusQuestion">
            修改问题
            <SvgIcon icon="mdi:arrow-up" />
          </button>
        </div>

        <section v-if="answer.items.length" class="qa-support">
          <header class="qa-support__head">
            <div>
              <span class="qa-result-kicker">
                <i />
                支撑记录
              </span>
              <h3>用于回答的记录</h3>
            </div>
            <span class="qa-support__count">
              <strong>{{ answer.items.length }}</strong>
              / {{ answer.total }} 条
            </span>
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

        <section v-if="answer.documents.length" class="qa-support">
          <header class="qa-support__head">
            <div>
              <span class="qa-result-kicker">
                <i />
                支撑资料
              </span>
              <h3>可核对的资料与原文</h3>
            </div>
            <span class="qa-support__count">
              <strong>{{ answer.documents.length }}</strong>
              / {{ answer.document_total }} 份
            </span>
          </header>
          <div class="qa-document-list">
            <QaDocumentItem
              v-for="hit in answer.documents"
              :key="hit.document.id"
              :hit="hit"
              @open="openDocument"
            />
          </div>
        </section>
      </div>
    </section>

    <RecordDrawer v-model:visible="recordVisible" :item-id="recordId" />
  </div>
</template>

<style src="./modules/qa-theme.css"></style>
