<script setup lang="ts">
import { computed, ref, watch } from 'vue';
import { useRouter } from 'vue-router';
import { useLoading } from '@sa/hooks';

import { ITEM_TYPES, colorOf, labelOf } from '@/constants/business';
import { formatLocator, libraryRelationLabel } from '@/constants/library';
import { formatDate, formatDateTime } from '@/utils/common';
import { fetchItemDetail, fetchItemLibraryLinks, fetchWorklogs } from '@/service/api';

defineOptions({
  name: 'RecordDrawer'
});

const props = defineProps<{ itemId: number | null }>();
const visible = defineModel<boolean>('visible', { required: true });

const router = useRouter();
const { loading, startLoading, endLoading } = useLoading();
const item = ref<Api.Item.Detail | null>(null);
const worklogs = ref<Api.Worklog.Item[]>([]);
const libraryLinks = ref<Api.Library.Link[]>([]);

const AI_SOURCE_LABELS: Record<string, string> = {
  rule: '规则解析',
  llm: '大模型解析'
};

const AI_SIGNAL_LABELS: Record<string, string> = {
  type: '记录类型',
  priority: '优先级',
  due_date: '截止日期',
  project: '项目',
  assignee: '负责人',
  tags: '标签',
  llm: '大模型'
};

const typeLabel = computed(() => (item.value ? labelOf(ITEM_TYPES, item.value.type) : ''));
const typeColor = computed(() => (item.value ? colorOf(ITEM_TYPES, item.value.type) : ''));
const recordContent = computed(() => item.value?.description || item.value?.raw_text || '');
const rawText = computed(() => {
  const raw = item.value?.raw_text?.trim();

  if (!raw || raw === item.value?.description?.trim()) return '';

  return raw;
});
const aiMeta = computed(() => item.value?.ai_meta ?? null);
const aiSource = computed(() => {
  const source = aiMeta.value?.source;
  return typeof source === 'string' ? source : null;
});
const aiSourceLabel = computed(() => {
  if (!aiSource.value) return '未记录来源';
  return AI_SOURCE_LABELS[aiSource.value] ?? aiSource.value;
});
const aiConfidence = computed(() => {
  const value = Number(aiMeta.value?.confidence);
  return Number.isFinite(value) ? Math.round(value * 100) : null;
});
const aiSignals = computed(() => {
  const matched = aiMeta.value?.matched;

  if (!Array.isArray(matched)) return [];

  return matched
    .filter((signal): signal is string => typeof signal === 'string')
    .map(signal => AI_SIGNAL_LABELS[signal] ?? signal);
});

let requestSeq = 0;

function sizeInKb(size: number) {
  return `${Math.max(1, Math.round(size / 1024))} KB`;
}

function formatDays(value?: number | null) {
  return value === null || value === undefined ? '-' : `${value} 人天`;
}

/** 详情页仍保留完整编辑能力，抽屉只做快速核对，需要深操作时在新标签页打开。 */
function openDetailPage() {
  if (!item.value) return;

  const { href } = router.resolve({ name: 'item', params: { id: item.value.id } });
  window.open(href, '_blank', 'noopener,noreferrer');
}

async function load(id: number) {
  const seq = ++requestSeq;
  startLoading();
  try {
    const [detailResult, worklogResult, linkResult] = await Promise.all([
      fetchItemDetail(id),
      fetchWorklogs({ item_id: id, pageSize: 200 }),
      fetchItemLibraryLinks(id)
    ]);

    if (seq !== requestSeq) return;

    if (!detailResult.error) item.value = detailResult.data ?? null;
    if (!worklogResult.error) worklogs.value = worklogResult.data?.items ?? [];
    if (!linkResult.error) libraryLinks.value = linkResult.data ?? [];
  } finally {
    if (seq === requestSeq) endLoading();
  }
}

watch([visible, () => props.itemId], ([show, id]) => {
  if (!show || !id) return;

  item.value = null;
  worklogs.value = [];
  libraryLinks.value = [];
  load(id);
});
</script>

<template>
  <NDrawer v-model:show="visible" placement="right" width="min(900px, 100vw)">
    <NDrawerContent :native-scrollbar="false" :body-content-style="{ padding: 0 }" closable>
      <template #header>
        <div class="record-drawer__title">
          <span>记录详情</span>
          <span v-if="item" class="record-drawer__code">{{ item.code }}</span>
        </div>
      </template>

      <div class="record-drawer">
        <NSpin :show="loading" class="block">
          <div v-if="item" class="record-drawer__body">
            <div class="record-drawer__badges">
              <StatusTag :status="item.status" />
              <PriorityTag :priority="item.priority" />
              <span
                class="record-drawer__type"
                :style="{ color: typeColor, background: `${typeColor}14` }"
              >
                {{ typeLabel }}
              </span>
            </div>

            <h2 class="record-drawer__heading">{{ item.title }}</h2>
            <p class="record-drawer__dates">
              创建于 {{ formatDateTime(item.created_at) }} · 最后更新 {{ formatDateTime(item.last_activity_at) }}
            </p>

            <section class="record-drawer__section record-drawer__section--facts">
              <div class="record-drawer__section-head">
                <h3>基本信息</h3>
              </div>
              <dl class="record-drawer__facts">
                <div>
                  <dt>项目</dt>
                  <dd>{{ item.project?.name ?? '未归类' }}</dd>
                </div>
                <div>
                  <dt>所属部门</dt>
                  <dd>{{ item.dept_name ?? '-' }}</dd>
                </div>
                <div>
                  <dt>负责人</dt>
                  <dd>{{ item.assignee?.display_name ?? '未指派' }}</dd>
                </div>
                <div>
                  <dt>提出人</dt>
                  <dd>{{ item.reporter?.display_name ?? '-' }}</dd>
                </div>
                <div>
                  <dt>记录类型</dt>
                  <dd>{{ typeLabel }}</dd>
                </div>
                <div>
                  <dt>截止日期</dt>
                  <dd class="tabular-nums">{{ item.due_date ?? '-' }}</dd>
                </div>
                <div>
                  <dt>完成时间</dt>
                  <dd class="tabular-nums">{{ formatDateTime(item.completed_at) }}</dd>
                </div>
                <div>
                  <dt>来源</dt>
                  <dd>{{ item.source ?? '-' }}</dd>
                </div>
                <div>
                  <dt>外部编号</dt>
                  <dd>{{ item.external_ref ?? '-' }}</dd>
                </div>
                <div>
                  <dt>最后活动</dt>
                  <dd class="tabular-nums">{{ formatDateTime(item.last_activity_at) }}</dd>
                </div>
              </dl>
            </section>

            <section class="record-drawer__section record-drawer__section--facts">
              <div class="record-drawer__section-head">
                <h3>工时与关联</h3>
              </div>
              <dl class="record-drawer__facts">
                <div>
                  <dt>估点</dt>
                  <dd class="tabular-nums">{{ formatDays(item.estimated_days) }}</dd>
                </div>
                <div>
                  <dt>已报工时</dt>
                  <dd class="tabular-nums">{{ formatDays(item.actual_days) }}</dd>
                </div>
                <div>
                  <dt>工时笔数</dt>
                  <dd class="tabular-nums">{{ item.worklog_count }} 笔</dd>
                </div>
                <div>
                  <dt>标签</dt>
                  <dd class="tabular-nums">{{ item.tags.length }} 个</dd>
                </div>
                <div>
                  <dt>附件</dt>
                  <dd class="tabular-nums">{{ item.attachments.length }} 个</dd>
                </div>
                <div>
                  <dt>关联资料</dt>
                  <dd class="tabular-nums">{{ libraryLinks.length }} 份</dd>
                </div>
                <div>
                  <dt>跟进记录</dt>
                  <dd class="tabular-nums">{{ item.logs.length }} 条</dd>
                </div>
              </dl>
            </section>

            <section class="record-drawer__section">
              <div class="record-drawer__section-head">
                <h3>记录内容</h3>
                <span>{{ recordContent.length }} 字</span>
              </div>
              <MarkdownBlock v-if="recordContent" :source="recordContent" />
              <p v-else class="m-0 text-13px text-muted">没有填写记录内容</p>

              <template v-if="rawText">
                <h4 class="record-drawer__subheading">录入原文</h4>
                <blockquote class="record-drawer__raw">{{ rawText }}</blockquote>
              </template>
            </section>

            <section v-if="aiMeta" class="record-drawer__section">
              <div class="record-drawer__section-head">
                <h3>AI 解析</h3>
                <span>
                  {{ aiSourceLabel }}
                  <template v-if="aiConfidence !== null"> · 置信度 {{ aiConfidence }}%</template>
                </span>
              </div>
              <div class="record-drawer__ai-card">
                <div v-if="aiSignals.length" class="record-drawer__ai-signals">
                  <span v-for="signal in aiSignals" :key="signal">{{ signal }}</span>
                </div>
                <p v-else class="record-drawer__empty-line">未记录命中的解析信号</p>
              </div>
            </section>

            <section v-if="item.tags.length" class="record-drawer__section">
              <h3>标签</h3>
              <div class="flex flex-wrap gap-6px">
                <span
                  v-for="tag in item.tags"
                  :key="tag.id"
                  class="rd-4px border px-7px text-12px leading-21px"
                  :style="{ color: tag.color, borderColor: `${tag.color}4d` }"
                >
                  {{ tag.name }}
                </span>
              </div>
            </section>

            <section v-if="worklogs.length" class="record-drawer__section">
              <div class="record-drawer__section-head">
                <h3>工时明细</h3>
                <span>{{ item.worklog_count }} 笔 · {{ formatDays(item.actual_days) }}</span>
              </div>
              <ul class="record-drawer__worklogs">
                <li v-for="worklog in worklogs" :key="worklog.id">
                  <div class="record-drawer__worklog-head">
                    <span class="tabular-nums">{{ formatDate(worklog.work_date) }}</span>
                    <strong class="tabular-nums">{{ worklog.days }} 人天</strong>
                    <span>{{ worklog.user?.display_name ?? '未知成员' }}</span>
                  </div>
                  <p v-if="worklog.note" class="record-drawer__worklog-note">{{ worklog.note }}</p>
                  <p v-else-if="worklog.content" class="record-drawer__worklog-note">{{ worklog.content }}</p>
                </li>
              </ul>
            </section>

            <section v-if="libraryLinks.length" class="record-drawer__section">
              <div class="record-drawer__section-head">
                <h3>关联资料</h3>
                <span>{{ libraryLinks.length }} 份</span>
              </div>
              <ul class="record-drawer__links">
                <li v-for="link in libraryLinks" :key="link.id">
                  <span class="record-drawer__link-icon">
                    <SvgIcon icon="mdi:file-document-outline" />
                  </span>
                  <div class="record-drawer__link-body">
                    <strong>{{ link.document?.title ?? '未命名资料' }}</strong>
                    <p class="record-drawer__link-meta">
                      {{ link.document?.project?.name ?? '未归类项目' }}
                      · V{{ link.version?.version_no ?? '?' }}
                      · {{ libraryRelationLabel(link.relation_type) }}
                      <template v-if="formatLocator(link.locator)"> · {{ formatLocator(link.locator) }}</template>
                    </p>
                    <p v-if="link.note" class="record-drawer__link-note">{{ link.note }}</p>
                    <blockquote v-if="link.quote" class="record-drawer__link-quote">{{ link.quote }}</blockquote>
                  </div>
                </li>
              </ul>
            </section>

            <section class="record-drawer__section">
              <div class="record-drawer__section-head">
                <h3>附件</h3>
                <span>{{ item.attachments.length }} 个</span>
              </div>
              <ul v-if="item.attachments.length" class="record-drawer__attachments">
                <li v-for="file in item.attachments" :key="file.id">
                  <SvgIcon icon="mdi:paperclip" />
                  <div class="record-drawer__attachment-body">
                    <a :href="file.url" target="_blank" rel="noopener noreferrer">{{ file.filename }}</a>
                    <p>
                      {{ sizeInKb(file.size) }}
                      <template v-if="file.uploader"> · {{ file.uploader.display_name }}</template>
                      · {{ formatDateTime(file.created_at) }}
                    </p>
                  </div>
                </li>
              </ul>
              <p v-else class="record-drawer__empty-line">暂无附件</p>
            </section>

            <section class="record-drawer__section">
              <div class="record-drawer__section-head">
                <h3>跟进记录</h3>
                <span>{{ item.logs.length }} 条</span>
              </div>
              <div class="record-drawer__log-scroll">
                <ItemTimeline v-if="item.logs.length" :logs="item.logs" />
                <p v-else class="record-drawer__empty-line">暂无跟进记录</p>
              </div>
            </section>
          </div>

          <NEmpty v-else-if="!loading" class="record-drawer__empty" description="暂时没有拿到记录详情" />
        </NSpin>
      </div>

      <template #footer>
        <div class="record-drawer__footer">
          <NButton type="primary" secondary :disabled="!item" @click="openDetailPage">
            <template #icon><SvgIcon icon="mdi:open-in-new" /></template>
            打开详情
          </NButton>
        </div>
      </template>
    </NDrawerContent>
  </NDrawer>
</template>

<style scoped>
.record-drawer__title {
  display: flex;
  align-items: center;
  gap: 9px;
  color: var(--th-ink);
  font-size: 15px;
  font-weight: 600;
}

.record-drawer__code {
  color: var(--th-muted);
  font-family: var(--font-family-mono, ui-monospace, monospace);
  font-size: 12px;
  font-weight: 500;
  font-variant-numeric: tabular-nums;
}

.record-drawer {
  min-height: 100%;
  background: var(--th-panel);
}

.record-drawer__body {
  padding: 18px 20px 28px;
}

.record-drawer__badges {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
}

.record-drawer__type {
  padding: 0 8px;
  border-radius: 4px;
  font-size: 12px;
  line-height: 21px;
}

.record-drawer__heading {
  margin: 12px 0 0;
  color: var(--th-ink);
  font-size: 20px;
  font-weight: 600;
  letter-spacing: -0.01em;
  line-height: 1.45;
}

.record-drawer__dates {
  margin: 7px 0 0;
  color: var(--th-muted);
  font-size: 12px;
  font-variant-numeric: tabular-nums;
}

.record-drawer__facts {
  display: grid;
  gap: 8px 16px;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  margin: 10px 0 0;
  padding: 10px 14px;
  border: 1px solid var(--th-line);
  border-radius: 10px;
  background: var(--th-sunken);
}

.record-drawer__facts > div {
  display: flex;
  min-width: 0;
  align-items: baseline;
  gap: 7px;
}

.record-drawer__facts dt {
  flex: 0 0 auto;
  color: var(--th-muted);
  font-size: 11px;
  line-height: 1.5;
}

.record-drawer__facts dd {
  min-width: 0;
  margin: 0;
  color: var(--th-ink);
  font-size: 13px;
  line-height: 1.55;
  overflow-wrap: anywhere;
}

.record-drawer__section {
  margin-top: 20px;
}

.record-drawer__section--facts {
  margin-top: 14px;
}

.record-drawer__section--facts .record-drawer__section-head {
  margin-bottom: 7px;
}

.record-drawer__section h3 {
  margin: 0 0 10px;
  color: var(--th-ink);
  font-size: 14px;
  font-weight: 600;
}

.record-drawer__subheading {
  margin: 16px 0 8px;
  color: var(--th-ink);
  font-size: 13px;
  font-weight: 600;
}

.record-drawer__raw {
  margin: 0;
  padding: 10px 13px;
  border-left: 3px solid var(--th-line);
  border-radius: 0 8px 8px 0;
  background: var(--th-sunken);
  color: var(--th-muted);
  font-size: 13px;
  line-height: 1.7;
  white-space: pre-wrap;
  overflow-wrap: anywhere;
}

.record-drawer__section-head {
  display: flex;
  align-items: baseline;
  gap: 8px;
  margin-bottom: 10px;
}

.record-drawer__section-head h3 {
  margin: 0;
}

.record-drawer__section-head span {
  color: var(--th-muted);
  font-size: 12px;
  font-variant-numeric: tabular-nums;
}

.record-drawer__attachments {
  margin: 0;
  padding: 0;
  overflow: hidden;
  border: 1px solid var(--th-line);
  border-radius: 9px;
  list-style: none;
}

.record-drawer__attachments li {
  display: flex;
  min-width: 0;
  align-items: center;
  gap: 7px;
  padding: 9px 12px;
  color: var(--th-muted);
  font-size: 12px;
}

.record-drawer__attachments li + li {
  border-top: 1px solid var(--th-line);
}

.record-drawer__attachment-body {
  min-width: 0;
  flex: 1;
}

.record-drawer__attachment-body a {
  display: block;
  overflow: hidden;
  color: var(--th-ink-soft);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.record-drawer__attachment-body a:hover {
  color: rgb(var(--primary-color));
  text-decoration: underline;
}

.record-drawer__attachment-body p {
  margin: 3px 0 0;
  color: var(--th-muted);
  font-size: 11px;
  font-variant-numeric: tabular-nums;
  line-height: 1.5;
}

.record-drawer__ai-card {
  padding: 12px 14px;
  border: 1px solid var(--th-line);
  border-radius: 10px;
  background: var(--th-sunken);
}

.record-drawer__ai-signals {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.record-drawer__ai-signals span {
  padding: 3px 8px;
  border: 1px solid var(--th-line);
  border-radius: 999px;
  background: var(--th-panel);
  color: var(--th-ink-soft);
  font-size: 11px;
}

.record-drawer__worklogs,
.record-drawer__links {
  margin: 0;
  padding: 0;
  overflow: hidden;
  border: 1px solid var(--th-line);
  border-radius: 10px;
  list-style: none;
}

.record-drawer__worklogs li,
.record-drawer__links li {
  padding: 11px 13px;
}

.record-drawer__worklogs li + li,
.record-drawer__links li + li {
  border-top: 1px solid var(--th-line);
}

.record-drawer__worklog-head {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
  color: var(--th-muted);
  font-size: 11px;
}

.record-drawer__worklog-head strong {
  color: rgb(var(--primary-color));
  font-size: 12px;
  font-weight: 650;
}

.record-drawer__worklog-head > span:last-child {
  margin-left: auto;
}

.record-drawer__worklog-note {
  margin: 5px 0 0;
  color: var(--th-ink-soft);
  font-size: 12px;
  line-height: 1.65;
  overflow-wrap: anywhere;
}

.record-drawer__links li {
  display: flex;
  min-width: 0;
  align-items: flex-start;
  gap: 10px;
}

.record-drawer__link-icon {
  display: grid;
  width: 34px;
  height: 38px;
  flex: 0 0 34px;
  place-items: center;
  border-radius: 9px;
  background: color-mix(in srgb, #0e9384 9%, var(--th-panel));
  color: #0e9384;
  font-size: 17px;
}

.dark .record-drawer__link-icon {
  background: rgb(79 209 197 / 0.1);
  color: #4fd1c5;
}

.record-drawer__link-body {
  min-width: 0;
  flex: 1;
}

.record-drawer__link-body strong {
  display: block;
  color: var(--th-ink);
  font-size: 13px;
  font-weight: 600;
  overflow-wrap: anywhere;
}

.record-drawer__link-meta,
.record-drawer__link-note {
  margin: 4px 0 0;
  color: var(--th-muted);
  font-size: 11px;
  line-height: 1.65;
  overflow-wrap: anywhere;
}

.record-drawer__link-note {
  color: var(--th-ink-soft);
  font-size: 12px;
}

.record-drawer__link-quote {
  margin: 6px 0 0;
  padding: 7px 10px;
  border-left: 2px solid color-mix(in srgb, #0e9384 40%, var(--th-line));
  border-radius: 0 6px 6px 0;
  background: var(--th-sunken);
  color: var(--th-ink-soft);
  font-size: 11.5px;
  line-height: 1.65;
  white-space: pre-wrap;
  overflow-wrap: anywhere;
}

.record-drawer__empty-line {
  margin: 0;
  color: var(--th-muted);
  font-size: 12px;
  line-height: 1.7;
}

.record-drawer__log-scroll {
  padding: 12px;
  border: 1px solid var(--th-line);
  border-radius: 9px;
}

.record-drawer__empty {
  padding: 80px 20px;
}

.record-drawer__footer {
  display: flex;
  width: 100%;
  justify-content: flex-end;
}

@media (min-width: 760px) {
  .record-drawer__facts {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }
}

@media (min-width: 1100px) {
  .record-drawer__facts {
    grid-template-columns: repeat(4, minmax(0, 1fr));
  }
}

@media (max-width: 480px) {
  .record-drawer__body {
    padding: 16px 16px 24px;
  }

  .record-drawer__heading {
    font-size: 18px;
  }

  .record-drawer__facts {
    grid-template-columns: 1fr;
  }

  .record-drawer__footer {
    justify-content: flex-start;
  }

  .record-drawer__footer :deep(.n-button) {
    width: 100%;
  }
}
</style>
