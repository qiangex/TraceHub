<script setup lang="ts">
import { computed, nextTick, ref } from 'vue';
import { useRouter } from 'vue-router';
import { useLoading } from '@sa/hooks';
import type { InputInst } from 'naive-ui';
import { askQuestion } from '@/service/api';
import { useAuthStore } from '@/store/modules/auth';
import SearchDocumentItem from './components/search-document-item.vue';
import SearchDocumentDrawer from './components/search-document-drawer.vue';
import SearchRecordItem from './components/search-record-item.vue';
import ItemDrawer from '@/components/custom/item-drawer.vue';
import { useRecentQuestions } from './modules/use-recent-questions';
import { useSearchSticky } from './modules/use-search-sticky';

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
const questionInput = ref<InputInst | null>(null);
const itemDrawerVisible = ref(false);
const itemDrawerItemId = ref<number | null>(null);
const documentDrawerVisible = ref(false);
const documentHitIndex = ref(0);
const documentHits = ref<Api.Library.DocumentHit[]>([]);
const hasAnswer = computed(() => Boolean(answer.value));
const {
  pageRoot,
  searchCard,
  searchCompact,
  scheduleMeasure: scheduleSearchStuckUpdate,
  resetSearchStuck,
  scrollToSearch
} = useSearchSticky(hasAnswer);
const { recentQuestions, rememberQuestion, clearRecentQuestions } = useRecentQuestions(
  () => authStore.userInfo.userId || 'guest'
);
const sourceLabel = computed(() => (answer.value?.source === 'llm' ? '大模型增强' : '规则检索'));
const canAsk = computed(() => Boolean(question.value.trim()) && !asking.value);
const answerLong = computed(() => (answer.value?.answer.length ?? 0) > 320);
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
    const { data, error } = await askQuestion(value, 10, includeHistory.value);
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

  router.push({ name: 'ledger_items', query: answer.value.query as Record<string, string> });
}

function viewInLibrary() {
  const keyword = answer.value?.query.keyword;
  router.push({
    name: 'library_documents',
    query: typeof keyword === 'string' && keyword ? { keyword } : {}
  });
}

function relaxTimeAndViewLedger() {
  if (!answer.value) return;

  const { due_after: _dueAfter, due_before: _dueBefore, created_after: _createdAfter, created_before: _createdBefore, ...rest } =
    answer.value.query;
  router.push({ name: 'ledger_items', query: rest as Record<string, string> });
}

function backToHome() {
  if (asking.value) return;

  answer.value = null;
  documentHits.value = [];
  documentHitIndex.value = 0;
  resetSearchStuck();
  answerExpanded.value = false;
  documentsExpanded.value = false;
  answeredQuestion.value = '';
  question.value = '';

  nextTick(() => {
    if (window.matchMedia('(max-width: 900px)').matches) {
      scrollToSearch();
    }
    questionInput.value?.focus();
  });
}

function openItem(item: Api.Item.ListItem) {
  itemDrawerItemId.value = item.id;
  itemDrawerVisible.value = true;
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

</script>

<template>
  <div
    ref="pageRoot"
    class="search-page flex min-h-0 w-full flex-1"
    :class="{ 'search-page--result': Boolean(answer) }"
  >
    <div class="search-page__aura" aria-hidden="true" />

    <div class="search-shell">
      <header v-if="!answer" class="search-hero">
        <h1>从记录和资料里，<strong>直接找到答案</strong></h1>
        <p>用一句话描述项目、人员、状态或时间。系统会先给出结论，再把支撑记录和原文线索整理出来。</p>
      </header>

      <section
        ref="searchCard"
        class="search-box"
        :class="{
          'search-box--sticky': Boolean(answer),
          'search-box--compact': searchCompact
        }"
      >
        <div class="search-box__row">
          <span class="search-box__icon"><SvgIcon icon="mdi:file-search-outline" /></span>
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
            class="search-box__button"
            type="primary"
            :loading="asking"
            :disabled="!canAsk"
            @click="ask()"
          >
            <template #icon><SvgIcon icon="mdi:magnify" /></template>
            {{ asking ? '检索中' : '开始检索' }}
          </NButton>
        </div>

        <div class="search-box__meta">
          <NCheckbox v-model:checked="includeHistory" size="small">包含资料历史版本</NCheckbox>
        </div>
      </section>

      <div v-if="asking && !answer" class="search-loading" aria-live="polite">
        <span class="search-loading__mark"><NSpin :size="24" /></span>
        <div>
          <h1>正在检索记录与资料</h1>
          <p>解析筛选条件，并核对记录与资料。</p>
        </div>
      </div>

      <article v-else-if="answer" ref="answerPanel" class="search-result">
        <header class="search-result__head">
          <div class="search-result__meta">
            <span class="search-answer-label"><i />检索结论</span>
            <span>{{ sourceLabel }}</span>
            <span v-if="asking" class="search-answer-updating"><NSpin :size="12" />正在更新</span>
            <button type="button" class="search-back-link" @click="backToHome">
              <SvgIcon icon="mdi:refresh" />
              新检索
            </button>
          </div>

          <h1>{{ answeredQuestion }}</h1>

          <p class="search-result__deck">
            命中 <strong>{{ answer.total }}</strong> 条记录、<strong>{{ answer.document_total }}</strong> 份资料
            <template v-if="answer.conditions.length"> · 已应用 {{ answer.conditions.length }} 个条件</template>
          </p>
        </header>

        <div class="search-result__layout">
          <main class="search-result__main">
            <section
              v-if="answer.items.length || answer.documents.length"
              class="search-answer-section"
            >
              <span class="search-section-kicker">结论</span>
              <article
                class="search-answer"
                :class="{ 'search-answer--collapsed': answerLong && !answerExpanded }"
              >
                <MarkdownBlock :source="answer.answer" />
              </article>
              <button
                v-if="answerLong"
                type="button"
                class="search-answer-toggle"
                @click="answerExpanded = !answerExpanded"
              >
                {{ answerExpanded ? '收起结论' : '展开完整结论' }}
                <SvgIcon :icon="answerExpanded ? 'mdi:chevron-up' : 'mdi:chevron-down'" />
              </button>
            </section>

            <p v-if="!answer.total && answer.documents.length" class="search-result__note">
              本次未命中记录，可继续核对下方资料原文线索。
            </p>

            <section v-if="answer.items.length" class="search-evidence">
              <header class="search-evidence__head">
                <span class="search-evidence__index">01</span>
                <div class="search-evidence__copy">
                  <h2>支撑记录</h2>
                  <p>命中的记录摘要，点击可查看完整上下文。</p>
                </div>
                <span class="search-evidence__count">{{ answer.items.length }} / {{ answer.total }} 条</span>
              </header>
              <div class="search-record-list">
                <SearchRecordItem
                  v-for="item in answer.items"
                  :key="item.id"
                  :item="item"
                  @open="openItem"
                />
              </div>
            </section>

            <section v-if="answer.documents.length" class="search-evidence">
              <header class="search-evidence__head">
                <span class="search-evidence__index">02</span>
                <div class="search-evidence__copy">
                  <h2>原文线索</h2>
                  <p>
                    {{
                      includeHistory
                        ? '包含资料历史版本，可继续打开原文核对。'
                        : '从当前资料版本中摘出的相关线索。'
                    }}
                  </p>
                </div>
                <span class="search-evidence__count">
                  {{ answer.documents.length }} / {{ answer.document_total }} 份
                </span>
              </header>
              <div class="search-document-ledger">
                <SearchDocumentItem
                  v-for="hit in visibleDocuments"
                  :key="`${hit.document.id}-${hit.version?.id ?? 'current'}`"
                  :hit="hit"
                  @open="openDocument"
                />
              </div>
              <div v-if="hiddenDocumentCount || documentsExpanded" class="search-document-more">
                <button type="button" @click="documentsExpanded = !documentsExpanded">
                  {{ documentsExpanded ? '收起资料' : `展开其余 ${hiddenDocumentCount} 份` }}
                  <SvgIcon :icon="documentsExpanded ? 'mdi:chevron-up' : 'mdi:chevron-down'" />
                </button>
              </div>
            </section>

            <section v-if="!answer.items.length && !answer.documents.length" class="search-empty">
              <span class="search-empty__mark"><SvgIcon icon="mdi:file-question-outline" /></span>
              <div>
                <h2>没有找到匹配记录或资料</h2>
                <p>可以放宽时间或状态条件，也可以直接去台账、资料库核对。</p>
              </div>
              <div class="search-empty__actions">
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

          <aside class="search-result__rail">
            <section class="search-rail-block">
              <span class="search-rail-block__label">命中概览</span>
              <div class="search-rail-stat">
                <strong>{{ answer.total }}</strong>
                <span>条记录</span>
              </div>
              <div class="search-rail-stat">
                <strong>{{ answer.document_total }}</strong>
                <span>份资料</span>
              </div>
              <NButton
                v-if="answer.total"
                size="small"
                secondary
                class="search-rail-action"
                @click="viewInLedger"
              >
                <template #icon><SvgIcon icon="mdi:table-search" /></template>
                在台账中核对
              </NButton>
              <NButton
                v-else-if="answer.document_total"
                size="small"
                secondary
                class="search-rail-action"
                @click="viewInLibrary"
              >
                <template #icon><SvgIcon icon="mdi:bookshelf" /></template>
                去资料库核对
              </NButton>
            </section>

            <section v-if="answer.conditions.length" class="search-rail-block">
              <span class="search-rail-block__label">本次检索条件</span>
              <div class="search-condition-list">
                <span v-for="condition in answer.conditions" :key="condition">{{ condition }}</span>
              </div>
            </section>

            <section class="search-rail-block search-rail-block--note">
              <span class="search-rail-block__label">检索说明</span>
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

      <div v-else class="search-start">
        <main class="search-start__main">
          <header class="search-start__head">
            <span class="search-kicker">常用问法</span>
            <h2>从一个问题开始</h2>
            <p>点击下面的问题直接检索，也可以在上方输入框里描述你真正想找的事。</p>
          </header>

          <div class="search-prompt-grid">
            <button
              v-for="example in EXAMPLE_QUESTIONS"
              :key="example.question"
              type="button"
              class="search-prompt"
              @click="ask(example.question)"
            >
              <span class="search-prompt__icon"><SvgIcon :icon="example.icon" /></span>
              <span class="search-prompt__body">
                <strong>{{ example.question }}</strong>
                <small>{{ example.scope }}</small>
              </span>
              <SvgIcon class="search-prompt__arrow" icon="mdi:arrow-top-right" />
            </button>
          </div>

          <footer class="search-welcome__foot">
            <span class="search-welcome__foot-label">覆盖范围</span>
            <span><SvgIcon icon="mdi:notebook-outline" />记录</span>
            <span><SvgIcon icon="mdi:file-document-outline" />资料原文</span>
            <span><SvgIcon icon="mdi:folder-outline" />项目</span>
            <span><SvgIcon icon="mdi:account-outline" />人员</span>
          </footer>
        </main>

        <aside class="search-start__rail">
          <section class="search-rail-block">
            <header class="search-side-head">
              <span>最近检索</span>
              <button v-if="recentQuestions.length" type="button" @click="clearRecentQuestions">清空</button>
            </header>
            <div v-if="recentQuestions.length" class="search-recent-list">
              <button
                v-for="item in recentQuestions"
                :key="item"
                type="button"
                class="search-recent-item"
                :disabled="asking"
                @click="ask(item)"
              >
                <SvgIcon icon="mdi:history" />
                <span>{{ item }}</span>
                <SvgIcon icon="mdi:arrow-top-right" />
              </button>
            </div>
            <p v-else class="search-side-empty">检索记录会保存在这里，方便下次继续。</p>
          </section>

          <section class="search-rail-block search-rail-block--note">
            <span class="search-rail-block__label">怎么问更准</span>
            <ul>
              <li>带上项目名、负责人或时间范围</li>
              <li>问“是否闭环”“是否超期”更容易得到结论</li>
              <li>勾选历史版本可以检索旧资料</li>
            </ul>
          </section>
        </aside>
      </div>
    </div>

    <ItemDrawer v-model:visible="itemDrawerVisible" :item-id="itemDrawerItemId" />
    <SearchDocumentDrawer
      v-model:visible="documentDrawerVisible"
      :hit="currentDocumentHit"
      :position="documentPosition"
      :query="answeredQuestion"
      @previous="showPreviousDocument"
      @next="showNextDocument"
    />
  </div>
</template>

<style src="@/styles/pages/search/search.css"></style>
