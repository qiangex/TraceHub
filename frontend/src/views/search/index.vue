<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue';
import { useRouter } from 'vue-router';
import { useLoading } from '@sa/hooks';
import type { InputInst } from 'naive-ui';
import { askAi } from '@/service/api';
import { useAuthStore } from '@/store/modules/auth';
import QaDocumentItem from './modules/qa-document-item.vue';
import QaDocumentDrawer from './modules/qa-document-drawer.vue';
import QaRecordItem from './modules/qa-record-item.vue';
import RecordDrawer from '@/components/custom/record-drawer.vue';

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

const RECENT_SEARCHES_PREFIX = 'tracehub:ledger-search:recent';
const MAX_RECENT_SEARCHES = 5;

const router = useRouter();
const authStore = useAuthStore();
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
const documentHitIndex = ref(0);
const documentHits = ref<Api.Library.DocumentHit[]>([]);
const searchStuck = ref(false);
let searchFrame = 0;
const recentSearchesKey = computed(
  () => `${RECENT_SEARCHES_PREFIX}:${authStore.userInfo.userId || 'guest'}`
);
const sourceLabel = computed(() => (answer.value?.source === 'llm' ? '大模型增强' : '规则检索'));
const canAsk = computed(() => Boolean(question.value.trim()) && !asking.value);
const answerLong = computed(() => (answer.value?.answer.length ?? 0) > 320);
const searchCompact = computed(() => Boolean(answer.value) || searchStuck.value);
const hasTimeFilter = computed(() => {
  const query = answer.value?.query ?? {};
  return ['due_after', 'due_before', 'created_after', 'created_before'].some(
    key => query[key] !== undefined && query[key] !== null && query[key] !== ''
  );
});
const currentDocumentHit = computed(
  () => documentHits.value[documentHitIndex.value] ?? documentHits.value[0] ?? null
);
const documentPosition = computed(() =>
  documentHits.value.length
    ? { index: documentHitIndex.value + 1, total: documentHits.value.length }
    : null
);
const visibleDocuments = computed(() => {
  const documents = answer.value?.documents ?? [];
  return documentsExpanded.value ? documents : documents.slice(0, 4);
});
const hiddenDocumentCount = computed(() => Math.max(0, (answer.value?.documents.length ?? 0) - 4));

function loadRecentQuestions() {
  try {
    const stored = JSON.parse(localStorage.getItem(recentSearchesKey.value) ?? '[]');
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
    localStorage.setItem(recentSearchesKey.value, JSON.stringify(next));
  } catch {
    // 浏览器禁用本地存储时，最近检索只在当前页面会话内保留。
  }
}

function clearRecentQuestions() {
  recentQuestions.value = [];

  try {
    localStorage.removeItem(recentSearchesKey.value);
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
    documentHits.value = data?.documents ?? [];
    documentHitIndex.value = 0;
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

function viewInLibrary() {
  const keyword = answer.value?.query.q;
  router.push({
    name: 'records_library',
    query: typeof keyword === 'string' && keyword ? { q: keyword } : {}
  });
}

function relaxTimeAndViewLedger() {
  if (!answer.value) return;

  const { due_after: _dueAfter, due_before: _dueBefore, created_after: _createdAfter, created_before: _createdBefore, ...rest } =
    answer.value.query;
  router.push({ name: 'records_ledger', query: rest as Record<string, string> });
}

function backToHome() {
  if (asking.value) return;

  answer.value = null;
  documentHits.value = [];
  documentHitIndex.value = 0;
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
  const index = documentHits.value.findIndex(item => item === hit);
  documentHitIndex.value = index >= 0 ? index : 0;
  documentDrawerVisible.value = true;
}

function showPreviousDocument() {
  if (documentHitIndex.value > 0) documentHitIndex.value -= 1;
}

function showNextDocument() {
  if (documentHitIndex.value < documentHits.value.length - 1) documentHitIndex.value += 1;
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

watch(
  () => authStore.userInfo.userId,
  () => loadRecentQuestions()
);

onBeforeUnmount(() => {
  window.removeEventListener('scroll', scheduleSearchStuckUpdate, true);
  window.removeEventListener('resize', scheduleSearchStuckUpdate);
  if (searchFrame) cancelAnimationFrame(searchFrame);
});
</script>

<template>
  <div
    ref="pageRoot"
    class="qa-page flex min-h-0 w-full flex-1"
    :class="{ 'qa-page--result': Boolean(answer) }"
  >
    <div class="qa-page__aura" aria-hidden="true" />

    <div class="qa-shell">
      <header v-if="!answer" class="qa-hero">
        <h1>从记录和资料里，<strong>直接找到答案</strong></h1>
        <p>用一句话描述项目、人员、状态或时间。系统会先给出结论，再把支撑记录和原文线索整理出来。</p>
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

      <div v-if="asking && !answer" class="qa-loading" aria-live="polite">
        <span class="qa-loading__mark"><NSpin :size="24" /></span>
        <div>
          <h1>正在检索台账</h1>
          <p>解析筛选条件，并核对记录与资料。</p>
        </div>
      </div>

      <article v-else-if="answer" ref="answerPanel" class="qa-result">
        <header class="qa-result__head">
          <div class="qa-result__meta">
            <span class="qa-answer-label"><i />检索结论</span>
            <span>{{ sourceLabel }}</span>
            <span v-if="asking" class="qa-answer-updating"><NSpin :size="12" />正在更新</span>
            <button type="button" class="qa-back-link" @click="backToHome">
              <SvgIcon icon="mdi:refresh" />
              新检索
            </button>
          </div>

          <h1>{{ answeredQuestion }}</h1>

          <p class="qa-result__deck">
            命中 <strong>{{ answer.total }}</strong> 条记录、<strong>{{ answer.document_total }}</strong> 份资料
            <template v-if="answer.conditions.length"> · 已应用 {{ answer.conditions.length }} 个条件</template>
          </p>
        </header>

        <div class="qa-result__layout">
          <main class="qa-result__main">
            <section
              v-if="answer.items.length || answer.documents.length"
              class="qa-answer-section"
            >
              <span class="qa-section-kicker">结论</span>
              <article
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
            </section>

            <p v-if="!answer.total && answer.documents.length" class="qa-result__note">
              本次未命中记录，可继续核对下方资料原文线索。
            </p>

            <section v-if="answer.items.length" class="qa-evidence">
              <header class="qa-evidence__head">
                <span class="qa-evidence__index">01</span>
                <div class="qa-evidence__copy">
                  <h2>支撑记录</h2>
                  <p>命中的记录摘要，点击可查看完整上下文。</p>
                </div>
                <span class="qa-evidence__count">{{ answer.items.length }} / {{ answer.total }} 条</span>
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

            <section v-if="answer.documents.length" class="qa-evidence">
              <header class="qa-evidence__head">
                <span class="qa-evidence__index">02</span>
                <div class="qa-evidence__copy">
                  <h2>原文线索</h2>
                  <p>
                    {{
                      includeHistory
                        ? '包含资料历史版本，可继续打开原文核对。'
                        : '从当前资料版本中摘出的相关线索。'
                    }}
                  </p>
                </div>
                <span class="qa-evidence__count">
                  {{ answer.documents.length }} / {{ answer.document_total }} 份
                </span>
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
                <p>可以放宽时间或状态条件，也可以直接去台账、资料库核对。</p>
              </div>
              <div class="qa-empty__actions">
                <button
                  v-if="hasTimeFilter"
                  type="button"
                  title="去掉本次的时间条件，到台账查看其余结果"
                  @click="relaxTimeAndViewLedger"
                >
                  放宽时间，去台账
                  <SvgIcon icon="mdi:calendar-remove-outline" />
                </button>
                <button type="button" @click="viewInLedger">
                  去台账核对
                  <SvgIcon icon="mdi:table-search" />
                </button>
                <button type="button" @click="focusQuestion">
                  修改问题
                  <SvgIcon icon="mdi:arrow-up" />
                </button>
              </div>
            </section>
          </main>

          <aside class="qa-result__rail">
            <section class="qa-rail-block">
              <span class="qa-rail-block__label">命中概览</span>
              <div class="qa-rail-stat">
                <strong>{{ answer.total }}</strong>
                <span>条记录</span>
              </div>
              <div class="qa-rail-stat">
                <strong>{{ answer.document_total }}</strong>
                <span>份资料</span>
              </div>
              <NButton
                v-if="answer.total"
                size="small"
                secondary
                class="qa-rail-action"
                @click="viewInLedger"
              >
                <template #icon><SvgIcon icon="mdi:table-search" /></template>
                在台账中核对
              </NButton>
              <NButton
                v-else-if="answer.document_total"
                size="small"
                secondary
                class="qa-rail-action"
                @click="viewInLibrary"
              >
                <template #icon><SvgIcon icon="mdi:bookshelf" /></template>
                去资料库核对
              </NButton>
            </section>

            <section v-if="answer.conditions.length" class="qa-rail-block">
              <span class="qa-rail-block__label">本次检索条件</span>
              <div class="qa-condition-list">
                <span v-for="condition in answer.conditions" :key="condition">{{ condition }}</span>
              </div>
            </section>

            <section class="qa-rail-block qa-rail-block--note">
              <span class="qa-rail-block__label">检索说明</span>
              <p>
                {{
                  sourceLabel === '规则检索'
                    ? '按项目、人员、状态和时间条件匹配记录与资料原文。'
                    : '由大模型结合命中的记录与资料生成结论，请以证据为准。'
                }}
              </p>
            </section>
          </aside>
        </div>
      </article>

      <div v-else class="qa-start">
        <main class="qa-start__main">
          <header class="qa-start__head">
            <span class="qa-kicker">常用问法</span>
            <h2>从一个问题开始</h2>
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
        </main>

        <aside class="qa-start__rail">
          <section class="qa-rail-block">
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

          <section class="qa-rail-block qa-rail-block--note">
            <span class="qa-rail-block__label">怎么问更准</span>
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
    <QaDocumentDrawer
      v-model:visible="documentDrawerVisible"
      :hit="currentDocumentHit"
      :position="documentPosition"
      :query="answeredQuestion"
      @previous="showPreviousDocument"
      @next="showNextDocument"
    />
  </div>
</template>

<style src="./modules/qa-theme.css"></style>
