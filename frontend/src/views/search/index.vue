<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref } from 'vue';
import { useRouter } from 'vue-router';
import { useLoading } from '@sa/hooks';
import type { InputInst } from 'naive-ui';
import { askAi } from '@/service/api';
import QaDocumentItem from './modules/qa-document-item.vue';
import QaDocumentDrawer from './modules/qa-document-drawer.vue';
import QaRecordItem from './modules/qa-record-item.vue';
import RecordDrawer from './modules/record-drawer.vue';

interface ExampleQuestion {
  question: string;
  scope: string;
  icon: string;
}

const EXAMPLE_QUESTIONS: ExampleQuestion[] = [
  {
    question: '测试项目还有哪些没闭环的问题',
    scope: '项目 · 状态',
    icon: 'mdi:view-dashboard-outline'
  },
  {
    question: '今天到期的记录',
    scope: '时间 · 到期',
    icon: 'mdi:calendar-clock-outline'
  },
  {
    question: '有哪些已经超期的',
    scope: '风险 · 超期',
    icon: 'mdi:alert-decagram-outline'
  },
  {
    question: '管理员负责的记录',
    scope: '人员 · 负责人',
    icon: 'mdi:account-search-outline'
  },
  {
    question: '最近 7 天提的需求',
    scope: '时间 · 需求',
    icon: 'mdi:clock-outline'
  },
  {
    question: '找接口规范里的权限校验要求',
    scope: '资料 · 原文',
    icon: 'mdi:file-search-outline'
  }
];

const RECENT_SEARCHES_KEY = 'tracehub:ledger-search:recent';
const MAX_RECENT_SEARCHES = 5;

const router = useRouter();
const { loading: asking, startLoading, endLoading } = useLoading();

const question = ref('');
const includeHistory = ref(false);
const answeredQuestion = ref('');
const answer = ref<Api.Ai.AskAnswer | null>(null);
const answerExpanded = ref(false);
const documentsExpanded = ref(false);
const answerPanel = ref<HTMLElement | null>(null);
const pageRoot = ref<HTMLElement | null>(null);
const searchCard = ref<HTMLElement | null>(null);
const questionInput = ref<InputInst | null>(null);
const recentQuestions = ref<string[]>([]);
const recordDrawerVisible = ref(false);
const recordItemId = ref<number | null>(null);
const documentDrawerVisible = ref(false);
const documentHit = ref<Api.Library.DocumentHit | null>(null);
const searchStuck = ref(false);
let searchFrame = 0;
const sourceLabel = computed(() => (answer.value?.source === 'llm' ? '大模型增强' : '规则检索'));
const canAsk = computed(() => Boolean(question.value.trim()) && !asking.value);
const answerLong = computed(() => (answer.value?.answer.length ?? 0) > 320);
const searchCompact = computed(() => Boolean(answer.value) && searchStuck.value);
const visibleDocuments = computed(() => {
  const documents = answer.value?.documents ?? [];
  return documentsExpanded.value ? documents : documents.slice(0, 4);
});
const hiddenDocumentCount = computed(() => Math.max(0, (answer.value?.documents.length ?? 0) - 4));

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

function measureSearchStuck() {
  searchFrame = 0;

  const root = pageRoot.value;
  const card = searchCard.value;
  const scroller = root?.closest('main');

  if (!root || !card || !scroller) return;

  const scrollerTop = scroller.getBoundingClientRect().top;
  searchStuck.value = Boolean(answer.value) && card.getBoundingClientRect().top <= scrollerTop + 0.5;
}

function scheduleSearchStuckUpdate() {
  if (searchFrame) return;

  searchFrame = requestAnimationFrame(measureSearchStuck);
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
    answerExpanded.value = false;
    documentsExpanded.value = false;
    answeredQuestion.value = data ? value : '';
    if (data) rememberQuestion(value);
    await nextTick();
    scheduleSearchStuckUpdate();

    if (window.matchMedia('(max-width: 900px)').matches) {
      answerPanel.value?.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }
  } finally {
    endLoading();
  }
}

function handleQuestionKeydown(event: KeyboardEvent) {
  if (event.key !== 'Enter' || event.shiftKey || event.isComposing || asking.value) return;

  event.preventDefault();
  void ask();
}

function viewInLedger() {
  if (!answer.value) return;

  router.push({ name: 'records_ledger', query: answer.value.query as Record<string, string> });
}

function backToHome() {
  if (asking.value) return;

  answer.value = null;
  searchStuck.value = false;
  answerExpanded.value = false;
  documentsExpanded.value = false;
  answeredQuestion.value = '';
  question.value = '';

  nextTick(() => {
    if (window.matchMedia('(max-width: 900px)').matches) {
      document.querySelector('.qa-search-card')?.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }
    questionInput.value?.focus();
  });
}

function openRecord(item: Api.Item.ListItem) {
  recordItemId.value = item.id;
  recordDrawerVisible.value = true;
}

function openDocument(hit: Api.Library.DocumentHit) {
  documentHit.value = hit;
  documentDrawerVisible.value = true;
}

function focusQuestion() {
  questionInput.value?.focus();
}

onMounted(() => {
  loadRecentQuestions();
  window.addEventListener('scroll', scheduleSearchStuckUpdate, { capture: true, passive: true });
  window.addEventListener('resize', scheduleSearchStuckUpdate, { passive: true });
  scheduleSearchStuckUpdate();
});

onBeforeUnmount(() => {
  window.removeEventListener('scroll', scheduleSearchStuckUpdate, true);
  window.removeEventListener('resize', scheduleSearchStuckUpdate);
  if (searchFrame) cancelAnimationFrame(searchFrame);
});
</script>

<template>
  <div ref="pageRoot" class="qa-page flex min-h-0 w-full flex-1">
    <div class="qa-page__aura" aria-hidden="true" />

    <div class="qa-shell">
      <header class="qa-hero">
        <div class="qa-hero__copy">
          <h1>从记录和资料里，<strong>直接找到答案</strong></h1>
          <p>用一句话描述项目、人员、状态或时间。系统会先给出结论，再把支撑记录和原文线索整理出来。</p>
        </div>
      </header>

      <section
        ref="searchCard"
        class="qa-search-card"
        :class="{
          'qa-search-card--sticky': Boolean(answer),
          'qa-search-card--compact': searchCompact
        }"
      >
        <div class="qa-search-row">
          <span class="qa-search-icon"><SvgIcon icon="mdi:file-search-outline" /></span>
          <NInput
            ref="questionInput"
            v-model:value="question"
            type="textarea"
            :bordered="false"
            :autosize="{ minRows: searchCompact ? 1 : 2, maxRows: searchCompact ? 2 : 5 }"
            maxlength="500"
            placeholder="例如：上周客户 A 项目提的那些问题处理完了吗"
            @keydown="handleQuestionKeydown"
          />
          <NButton
            class="qa-search-button"
            type="primary"
            :loading="asking"
            :disabled="!canAsk"
            @click="ask()"
          >
            <template #icon><SvgIcon icon="mdi:magnify" /></template>
            {{ asking ? '检索中' : '开始检索' }}
          </NButton>
        </div>

        <div class="qa-search-meta">
          <NCheckbox v-model:checked="includeHistory" size="small">包含资料历史版本</NCheckbox>
        </div>
      </section>

      <div class="qa-workspace" :class="{ 'qa-workspace--result': Boolean(answer) }">
        <main ref="answerPanel" class="qa-main">
          <div v-if="asking && !answer" class="qa-loading" aria-live="polite">
            <span class="qa-loading__mark"><NSpin :size="24" /></span>
            <div>
              <h1>正在检索台账</h1>
              <p>解析筛选条件，并核对记录与资料。</p>
            </div>
          </div>

          <template v-else-if="answer">
            <section class="qa-answer-card">
              <div class="qa-answer-card__content">
                <div class="qa-answer-card__meta">
                  <span class="qa-answer-label"><i />检索结论</span>
                  <span>{{ sourceLabel }}</span>
                  <span v-if="asking" class="qa-answer-updating"><NSpin :size="12" />正在更新</span>
                  <button type="button" class="qa-back-link" @click="backToHome">
                    <SvgIcon icon="mdi:refresh" />
                    新检索
                  </button>
                </div>

                <h1>{{ answeredQuestion }}</h1>

                <article
                  v-if="answer.items.length || answer.documents.length"
                  class="qa-answer"
                  :class="{ 'qa-answer--collapsed': answerLong && !answerExpanded }"
                >
                  <MarkdownBlock :source="answer.answer" />
                </article>
                <button
                  v-if="answerLong"
                  type="button"
                  class="qa-answer-toggle"
                  @click="answerExpanded = !answerExpanded"
                >
                  {{ answerExpanded ? '收起结论' : '展开完整结论' }}
                  <SvgIcon :icon="answerExpanded ? 'mdi:chevron-up' : 'mdi:chevron-down'" />
                </button>
              </div>

              <aside class="qa-answer-stats">
                <span class="qa-answer-stats__title">
                  <SvgIcon icon="mdi:chart-box-outline" />
                  命中概览
                </span>
                <div class="qa-stat">
                  <strong>{{ answer.total }}</strong>
                  <span>条记录</span>
                </div>
                <div class="qa-stat">
                  <strong>{{ answer.document_total }}</strong>
                  <span>份资料</span>
                </div>
                <p v-if="!answer.total && answer.documents.length" class="qa-answer-stats__note">
                  本次未命中记录，可继续核对下方资料原文线索。
                </p>
                <NButton
                  v-if="answer.total"
                  size="small"
                  secondary
                  class="qa-ledger-action"
                  @click="viewInLedger"
                >
                  <template #icon><SvgIcon icon="mdi:table-search" /></template>
                  在台账中核对
                </NButton>
              </aside>
            </section>

            <section v-if="answer.conditions.length" class="qa-condition-card">
              <div class="qa-condition-card__label">
                <SvgIcon icon="mdi:filter-variant" />
                <span>本次检索条件</span>
              </div>
              <div class="qa-condition-list">
                <span v-for="condition in answer.conditions" :key="condition">{{ condition }}</span>
              </div>
            </section>

            <section v-if="answer.items.length" class="qa-evidence-section">
              <header class="qa-evidence-head">
                <span class="qa-evidence-head__icon"><SvgIcon icon="mdi:notebook-outline" /></span>
                <div>
                  <h2>支撑记录</h2>
                </div>
                <span class="qa-evidence-head__count">{{ answer.items.length }} / {{ answer.total }} 条</span>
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

            <section v-if="answer.documents.length" class="qa-evidence-section">
              <header class="qa-evidence-head">
                <span class="qa-evidence-head__icon qa-evidence-head__icon--doc">
                  <SvgIcon icon="mdi:file-document-multiple-outline" />
                </span>
                <div>
                  <h2>原文线索</h2>
                </div>
                <span class="qa-evidence-head__count">{{ answer.documents.length }} / {{ answer.document_total }} 份</span>
              </header>
              <div class="qa-document-ledger">
                <QaDocumentItem
                  v-for="hit in visibleDocuments"
                  :key="`${hit.document.id}-${hit.version?.id ?? 'current'}`"
                  :hit="hit"
                  @open="openDocument"
                />
              </div>
              <div v-if="hiddenDocumentCount || documentsExpanded" class="qa-document-more">
                <button type="button" @click="documentsExpanded = !documentsExpanded">
                  {{ documentsExpanded ? '收起资料' : `展开其余 ${hiddenDocumentCount} 份` }}
                  <SvgIcon :icon="documentsExpanded ? 'mdi:chevron-up' : 'mdi:chevron-down'" />
                </button>
              </div>
            </section>

            <section v-if="!answer.items.length && !answer.documents.length" class="qa-empty">
              <span class="qa-empty__mark"><SvgIcon icon="mdi:file-question-outline" /></span>
              <div>
                <h2>没有找到匹配记录或资料</h2>
                <p>可以调整项目、人员、状态或时间后再试。</p>
              </div>
              <button type="button" @click="focusQuestion">
                修改问题
                <SvgIcon icon="mdi:arrow-up" />
              </button>
            </section>
          </template>

          <template v-else>
            <section class="qa-welcome">
              <header class="qa-welcome__head">
                <span class="qa-kicker">常用问法</span>
                <h1>从一个问题开始</h1>
                <p>点击下面的问题直接检索，也可以在上方输入框里描述你真正想找的事。</p>
              </header>

              <div class="qa-prompt-grid">
                <button
                  v-for="example in EXAMPLE_QUESTIONS"
                  :key="example.question"
                  type="button"
                  class="qa-prompt"
                  @click="ask(example.question)"
                >
                  <span class="qa-prompt__icon"><SvgIcon :icon="example.icon" /></span>
                  <span class="qa-prompt__body">
                    <strong>{{ example.question }}</strong>
                    <small>{{ example.scope }}</small>
                  </span>
                  <SvgIcon class="qa-prompt__arrow" icon="mdi:arrow-top-right" />
                </button>
              </div>

              <footer class="qa-welcome__foot">
                <span class="qa-welcome__foot-label">覆盖范围</span>
                <span><SvgIcon icon="mdi:notebook-outline" />记录</span>
                <span><SvgIcon icon="mdi:file-document-outline" />资料原文</span>
                <span><SvgIcon icon="mdi:folder-outline" />项目</span>
                <span><SvgIcon icon="mdi:account-outline" />人员</span>
              </footer>
            </section>
          </template>
        </main>

        <aside v-if="!answer" class="qa-side">
          <section class="qa-side-card">
            <header class="qa-side-head">
              <span>最近检索</span>
              <button v-if="recentQuestions.length" type="button" @click="clearRecentQuestions">清空</button>
            </header>
            <div v-if="recentQuestions.length" class="qa-recent-list">
              <button
                v-for="item in recentQuestions"
                :key="item"
                type="button"
                class="qa-recent-item"
                :disabled="asking"
                @click="ask(item)"
              >
                <SvgIcon icon="mdi:history" />
                <span>{{ item }}</span>
                <SvgIcon icon="mdi:arrow-top-right" />
              </button>
            </div>
            <p v-else class="qa-side-empty">检索记录会保存在这里，方便下次继续。</p>
          </section>

          <section class="qa-side-card qa-side-card--info">
            <span class="qa-info-icon"><SvgIcon icon="mdi:lightbulb-on-outline" /></span>
            <h2>怎么问更准</h2>
            <ul>
              <li>带上项目名、负责人或时间范围</li>
              <li>问“是否闭环”“是否超期”更容易得到结论</li>
              <li>勾选历史版本可以检索旧资料</li>
            </ul>
          </section>
        </aside>
      </div>
    </div>

    <RecordDrawer v-model:visible="recordDrawerVisible" :item-id="recordItemId" />
    <QaDocumentDrawer v-model:visible="documentDrawerVisible" :hit="documentHit" />
  </div>
</template>

<style src="./modules/qa-theme.css"></style>
