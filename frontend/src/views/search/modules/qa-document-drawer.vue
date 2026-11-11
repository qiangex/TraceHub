<script setup lang="ts">
import { computed, ref, watch } from 'vue';
import { useLoading } from '@sa/hooks';
import { formatFileSize, formatLocator, libraryCategoryLabel } from '@/constants/library';
import { downloadLibraryVersion, fetchLibraryDocument } from '@/service/api';
import { formatDateTime } from '@/utils/common';

defineOptions({
  name: 'QaDocumentDrawer'
});

const props = defineProps<{
  hit: Api.Library.DocumentHit | null;
  /** 当前命中在本次结果中的位置，例如第 2 / 4 份 */
  position?: { index: number; total: number } | null;
  /** 本次检索的问题，用于在片段里标出检索词 */
  query?: string;
}>();

const emit = defineEmits<{ previous: []; next: [] }>();

const visible = defineModel<boolean>('visible', { required: true });

const { loading, startLoading, endLoading } = useLoading();
const detail = ref<Api.Library.Detail | null>(null);
const previewVisible = ref(false);
const snippetExpanded = ref(false);
const factsExpanded = ref(true);
let requestSeq = 0;

const documentId = computed(() => props.hit?.document.id ?? null);
const versionId = computed(() => props.hit?.version?.id ?? null);
const document = computed(() => detail.value ?? props.hit?.document ?? null);
const version = computed(
  () =>
    detail.value?.versions.find(item => item.id === versionId.value) ??
    props.hit?.version ??
    detail.value?.current_version ??
    null
);
const locatorLabel = computed(() => formatLocator(props.hit?.locator));
const matchLabel = computed(() => {
  if (props.hit?.match_type === 'title') return '标题包含检索词';
  if (props.hit?.match_type === 'filename') return '文件名包含检索词';
  if (props.hit?.match_type === 'semantic') return '语义相近';
  return '正文包含检索词';
});
const matchHint = computed(() => {
  if (props.hit?.match_type === 'semantic') return '按语义相似度召回，请以片段原文为准。';
  if (props.hit?.match_type === 'title') return '资料标题中出现了检索词。';
  if (props.hit?.match_type === 'filename') return '文件名中出现了检索词。';
  return '正文中出现了检索词。';
});
const canPrevious = computed(() => (props.position?.index ?? 1) > 1);
const canNext = computed(() => {
  const position = props.position;
  return Boolean(position && position.index < position.total);
});
const sourceActionLabel = computed(() => (locatorLabel.value ? '在原文中定位' : '查看原文'));
const historicalVersion = computed(
  () =>
    Boolean(
      version.value &&
        document.value?.current_version &&
        version.value.id !== document.value.current_version.id
    )
);
const currentVersionLabel = computed(() =>
  document.value?.current_version ? `V${document.value.current_version.version_no}` : '暂无'
);
const highlightedSnippet = computed(() => {
  const text = props.hit?.snippet ?? '';
  if (!text) return [];

  const terms = extractTerms(props.query ?? '', text);
  if (!terms.length) return [{ text, matched: false }];

  const pattern = new RegExp(`(${terms.map(escapeRegExp).join('|')})`, 'gi');
  return text
    .split(pattern)
    .filter(Boolean)
    .map(part => ({ text: part, matched: terms.some(term => term.toLowerCase() === part.toLowerCase()) }));
});

const snippetHasMatch = computed(() => highlightedSnippet.value.some(part => part.matched));
const showSnippetToggle = computed(() => (props.hit?.snippet?.length ?? 0) > 260);

function escapeRegExp(value: string) {
  return value.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
}

/**
 * 从问题里抽出能在片段中命中的词。
 *
 * 先用完整检索短语，再用去掉口语连接词后的词段；如果片段里只出现其中一部分，
 * 就退到这些词段的二元词，避免“语义召回片段明明包含关键词却完全不高亮”。
 */
function extractTerms(query: string, text: string) {
  const cleaned = query
    .replace(/^[\s]*(?:请|麻烦|帮我|帮忙)*(?:找|查|看|搜|检索|查询|查查|看看)?[\s]*/u, '')
    .trim();
  const segments = cleaned
    .split(/[\s,，。；;：:、?？!！"'“”‘’()（）[\]【】/]+|的|里|中|内|有关|相关|关于|要求/u)
    .map(term => term.trim())
    .filter(term => term.length >= 2);
  const lowerText = text.toLowerCase();
  const direct = segments.filter(term => lowerText.includes(term.toLowerCase()));
  if (direct.length) return uniqueTerms([cleaned, ...direct]);

  const bigrams = segments.flatMap(term =>
    Array.from({ length: Math.max(0, term.length - 1) }, (_, index) => term.slice(index, index + 2))
  );
  return uniqueTerms(bigrams.filter(term => lowerText.includes(term.toLowerCase())));
}

function uniqueTerms(terms: string[]) {
  return [...new Set(terms.filter(term => term.length >= 2))].sort(
    (left, right) => right.length - left.length
  );
}

async function load() {
  if (!visible.value || !documentId.value) return;

  const seq = ++requestSeq;
  detail.value = null;
  startLoading();
  try {
    const { data, error } = await fetchLibraryDocument(documentId.value);

    if (seq === requestSeq && !error) detail.value = data ?? null;
  } finally {
    if (seq === requestSeq) endLoading();
  }
}

watch([visible, documentId, versionId], load);

watch(
  () => props.hit,
  () => {
    snippetExpanded.value = false;
    factsExpanded.value = true;
  }
);
</script>

<template>
  <NDrawer v-model:show="visible" placement="right" width="min(960px, 100vw)">
    <NDrawerContent :native-scrollbar="false" :body-content-style="{ padding: 0 }" closable>
      <template #header>
        <div class="qa-document-drawer__title">
          <span class="qa-document-drawer__title-text">资料命中</span>
          <span v-if="position" class="qa-document-drawer__position">
            第 {{ position.index }} / {{ position.total }} 份
          </span>
          <span v-if="version" class="qa-document-drawer__version">V{{ version.version_no }}</span>
          <div v-if="position && position.total > 1" class="qa-document-drawer__steps">
            <NButton size="tiny" quaternary :disabled="!canPrevious" @click="emit('previous')">
              <template #icon><SvgIcon icon="mdi:chevron-left" /></template>
              上一份
            </NButton>
            <NButton size="tiny" quaternary :disabled="!canNext" @click="emit('next')">
              下一份
              <template #icon><SvgIcon icon="mdi:chevron-right" /></template>
            </NButton>
          </div>
        </div>
      </template>

      <div class="qa-document-drawer">
        <NSpin :show="loading" class="block">
          <div v-if="document" class="qa-document-drawer__body">
            <div class="qa-document-drawer__heading">
              <div class="qa-document-drawer__heading-copy">
                <div class="qa-document-drawer__badges">
                  <span class="qa-document-drawer__match" :title="matchHint">{{ matchLabel }}</span>
                  <span>{{ libraryCategoryLabel(document.category) }}</span>
                  <span v-if="hit?.ocr_used" class="qa-document-drawer__ocr">OCR</span>
                </div>
                <h2>{{ document.title }}</h2>
                <p class="qa-document-drawer__meta">
                  {{ document.project?.name ?? '未归类项目' }}
                  <template v-if="locatorLabel"> · {{ locatorLabel }}</template>
                  <template v-if="version?.original_filename"> · {{ version.original_filename }}</template>
                </p>
              </div>
            </div>

            <div class="qa-document-drawer__actions">
              <NButton type="primary" size="small" @click="previewVisible = true">
                <template #icon><SvgIcon icon="mdi:file-search-outline" /></template>
                {{ sourceActionLabel }}
              </NButton>
              <NButton
                v-if="version"
                size="small"
                secondary
                @click="downloadLibraryVersion(version.id)"
              >
                <template #icon><SvgIcon icon="mdi:download-outline" /></template>
                下载原文件
              </NButton>
            </div>

            <section v-if="hit?.snippet" class="qa-document-drawer__snippet">
              <header class="qa-document-drawer__snippet-head">
                <span>命中片段</span>
                <span v-if="locatorLabel" class="qa-document-drawer__locator">{{ locatorLabel }}</span>
              </header>
              <blockquote
                class="qa-document-drawer__quote"
                :class="{ 'qa-document-drawer__quote--clamped': showSnippetToggle && !snippetExpanded }"
              >
                <template v-for="(part, index) in highlightedSnippet" :key="index">
                  <mark v-if="part.matched">{{ part.text }}</mark>
                  <template v-else>{{ part.text }}</template>
                </template>
              </blockquote>
              <p v-if="!snippetHasMatch && hit?.match_type === 'semantic'" class="qa-document-drawer__snippet-note">
                该片段由语义相似度召回，未包含检索词原文，请以原文核对。
              </p>
              <button
                v-if="showSnippetToggle"
                type="button"
                class="qa-document-drawer__snippet-toggle"
                @click="snippetExpanded = !snippetExpanded"
              >
                {{ snippetExpanded ? '收起片段' : '展开完整片段' }}
                <SvgIcon :icon="snippetExpanded ? 'mdi:chevron-up' : 'mdi:chevron-down'" />
              </button>
            </section>

            <NAlert v-if="hit?.duplicate_count" type="info" :bordered="false" class="qa-document-drawer__notice">
              另有 {{ hit.duplicate_count }} 份相同文件已合并，避免把同一份内容当成多条证据。
            </NAlert>

            <NAlert
              v-if="historicalVersion"
              type="warning"
              :bordered="false"
              class="qa-document-drawer__notice"
            >
              本次命中的是历史版本 V{{ version?.version_no }}，当前版本为 {{ currentVersionLabel }}。
            </NAlert>

            <section class="qa-document-drawer__facts">
              <button
                type="button"
                class="qa-document-drawer__facts-toggle"
                :aria-expanded="factsExpanded"
                @click="factsExpanded = !factsExpanded"
              >
                <span>资料信息</span>
                <span class="qa-document-drawer__facts-summary">
                  {{ libraryCategoryLabel(document.category) }} · {{ currentVersionLabel }} ·
                  {{ document.version_count }} 个版本
                </span>
                <SvgIcon
                  class="qa-document-drawer__facts-chevron"
                  :icon="factsExpanded ? 'mdi:chevron-up' : 'mdi:chevron-down'"
                />
              </button>

              <div v-show="factsExpanded" class="qa-document-drawer__facts-body">
                <dl class="qa-document-drawer__facts-grid">
                  <div>
                    <dt>项目</dt>
                    <dd>{{ document.project?.name ?? '未归类项目' }}</dd>
                  </div>
                  <div>
                    <dt>资料分类</dt>
                    <dd>{{ libraryCategoryLabel(document.category) }}</dd>
                  </div>
                  <div>
                    <dt>当前版本</dt>
                    <dd>{{ currentVersionLabel }}</dd>
                  </div>
                  <div>
                    <dt>版本数量</dt>
                    <dd>{{ document.version_count }} 个</dd>
                  </div>
                  <div>
                    <dt>关联记录</dt>
                    <dd>{{ document.link_count }} 条</dd>
                  </div>
                  <div>
                    <dt>上传人</dt>
                    <dd>{{ document.uploader?.display_name ?? '未知' }}</dd>
                  </div>
                  <div>
                    <dt>创建时间</dt>
                    <dd class="tabular-nums">{{ formatDateTime(document.created_at) }}</dd>
                  </div>
                  <div>
                    <dt>最后更新</dt>
                    <dd class="tabular-nums">{{ formatDateTime(document.updated_at) }}</dd>
                  </div>
                </dl>

                <div v-if="document.description" class="qa-document-drawer__description">
                  <h3>资料说明</h3>
                  <p>{{ document.description }}</p>
                </div>

                <div v-if="version" class="qa-document-drawer__file">
                  <span class="qa-document-drawer__file-icon">
                    <SvgIcon icon="mdi:file-document-outline" />
                  </span>
                  <div>
                    <strong>{{ version.original_filename }}</strong>
                    <p>
                      {{ version.extension.replace('.', '').toUpperCase() }} ·
                      {{ formatFileSize(version.size) }}
                      <template v-if="version.uploader"> · {{ version.uploader.display_name }}</template>
                    </p>
                  </div>
                </div>
              </div>
            </section>
          </div>

          <NEmpty v-else-if="!loading" class="qa-document-drawer__empty" description="暂时没有拿到资料详情" />
        </NSpin>
      </div>
    </NDrawerContent>
  </NDrawer>

  <LibraryPreviewDialog
    v-model:visible="previewVisible"
    :document-id="documentId"
    :version-id="version?.id ?? null"
    :locator="hit?.locator"
  />
</template>

<style scoped>
.qa-document-drawer,
.qa-document-drawer__title {
  --qa-accent: rgb(var(--primary-color));
  --qa-accent-soft: color-mix(in srgb, var(--qa-accent) 9%, var(--th-panel));
  --qa-accent-line: color-mix(in srgb, var(--qa-accent) 26%, var(--th-line));
  --qa-doc-accent: #0e9384;
  --qa-doc-soft: #e8f8f4;
  --qa-doc-mark: color-mix(in srgb, var(--qa-doc-accent) 20%, transparent);
}

.dark .qa-document-drawer,
.dark .qa-document-drawer__title {
  --qa-accent-soft: rgb(37 99 235 / 0.12);
  --qa-accent-line: rgb(96 165 250 / 0.28);
  --qa-doc-accent: #4fd1c5;
  --qa-doc-soft: rgb(79 209 197 / 0.1);
  --qa-doc-mark: rgb(79 209 197 / 0.22);
}

.qa-document-drawer__title {
  display: flex;
  min-width: 0;
  align-items: center;
  gap: 8px;
  color: var(--th-ink);
  font-size: 15px;
  font-weight: 600;
}

.qa-document-drawer__title-text {
  flex: 0 0 auto;
}

.qa-document-drawer__position {
  flex: 0 0 auto;
  color: var(--th-muted);
  font-size: 11.5px;
  font-weight: 500;
  font-variant-numeric: tabular-nums;
}

.qa-document-drawer__version {
  flex: 0 0 auto;
  padding: 1px 7px;
  border-radius: 5px;
  background: var(--qa-doc-soft);
  color: var(--qa-doc-accent);
  font-size: 11px;
  font-weight: 600;
}

.qa-document-drawer__steps {
  display: flex;
  flex: 0 0 auto;
  align-items: center;
  gap: 2px;
  margin-left: auto;
}

.qa-document-drawer {
  min-height: 100%;
  background: var(--th-panel);
}

.qa-document-drawer__body {
  padding: 20px 24px 30px;
}

.qa-document-drawer__badges {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 7px;
  color: var(--th-muted);
  font-size: 11px;
}

.qa-document-drawer__badges > span {
  padding: 3px 9px;
  border: 1px solid var(--th-line);
  border-radius: 999px;
  background: var(--th-sunken);
}

.qa-document-drawer__badges .qa-document-drawer__match {
  border-color: var(--qa-accent-line);
  background: var(--qa-accent-soft);
  color: var(--qa-accent);
  font-weight: 600;
}

.qa-document-drawer__badges .qa-document-drawer__ocr {
  border-color: transparent;
  background: var(--th-warn-soft);
  color: var(--th-warn);
}

.qa-document-drawer__heading {
  min-width: 0;
}

.qa-document-drawer h2 {
  margin: 12px 0 0;
  color: var(--th-ink);
  font-size: 21px;
  font-weight: 650;
  letter-spacing: -0.02em;
  line-height: 1.45;
  overflow-wrap: anywhere;
}

.qa-document-drawer__meta {
  margin: 7px 0 0;
  color: var(--th-muted);
  font-size: 12px;
  line-height: 1.7;
  overflow-wrap: anywhere;
}

.qa-document-drawer__actions {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
  margin-top: 16px;
}

.qa-document-drawer__snippet {
  margin-top: 18px;
}

.qa-document-drawer__snippet-head {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 8px 14px;
  margin-bottom: 8px;
  color: var(--th-ink);
  font-size: 13px;
  font-weight: 650;
}

.qa-document-drawer__locator {
  color: var(--qa-doc-accent);
  font-size: 11.5px;
  font-weight: 600;
}

.qa-document-drawer__quote {
  margin: 0;
  padding: 18px 20px;
  border: 1px solid color-mix(in srgb, var(--qa-doc-accent) 20%, var(--th-line));
  border-radius: 12px;
  background:
    linear-gradient(135deg, color-mix(in srgb, var(--qa-doc-soft) 54%, var(--th-panel)), var(--th-panel) 72%);
  color: var(--th-ink-soft);
  font-size: 14px;
  line-height: 1.9;
  white-space: pre-wrap;
  overflow-wrap: anywhere;
}

.qa-document-drawer__quote mark {
  padding: 0 2px;
  border-radius: 3px;
  background: var(--qa-doc-mark);
  color: inherit;
  font-weight: 600;
}

.qa-document-drawer__quote--clamped {
  max-height: 260px;
  overflow: hidden;
  mask-image: linear-gradient(to bottom, #000 0%, #000 76%, transparent 100%);
}

.qa-document-drawer__snippet-toggle {
  display: inline-flex;
  align-items: center;
  gap: 3px;
  margin-top: 7px;
  padding: 3px 0;
  border: 0;
  background: transparent;
  color: var(--qa-doc-accent);
  font: inherit;
  font-size: 11.5px;
  cursor: pointer;
}

.qa-document-drawer__snippet-toggle:hover {
  text-decoration: underline;
  text-underline-offset: 2px;
}

.qa-document-drawer__snippet-note {
  margin: 7px 0 0;
  color: var(--th-muted);
  font-size: 11px;
  line-height: 1.6;
}

.qa-document-drawer__notice {
  margin-top: 12px;
}

.qa-document-drawer__facts {
  margin-top: 18px;
  border: 1px solid var(--th-line);
  border-radius: 12px;
  background: color-mix(in srgb, var(--th-sunken) 48%, var(--th-panel));
  overflow: hidden;
}

.qa-document-drawer__facts-toggle {
  display: flex;
  width: 100%;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 6px 14px;
  padding: 11px 14px;
  border: 0;
  background: transparent;
  color: var(--th-ink);
  font-size: 12.5px;
  font-weight: 600;
  cursor: pointer;
  text-align: left;
}

.qa-document-drawer__facts-toggle:hover {
  background: color-mix(in srgb, var(--th-sunken) 42%, transparent);
}

.qa-document-drawer__facts-toggle:focus-visible {
  outline: 2px solid var(--qa-doc-accent);
  outline-offset: -2px;
}

.qa-document-drawer__facts-chevron {
  color: var(--th-muted);
  font-size: 14px;
}

.qa-document-drawer__facts-body {
  border-top: 1px solid var(--th-line);
}

.qa-document-drawer__facts-summary {
  margin-left: auto;
  color: var(--th-muted);
  font-size: 10.5px;
  font-weight: 500;
}

.qa-document-drawer__facts-grid {
  display: grid;
  gap: 8px 16px;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  margin: 0;
  padding: 12px 14px;
}

.qa-document-drawer__facts-grid > div {
  display: flex;
  min-width: 0;
  align-items: baseline;
  gap: 7px;
}

.qa-document-drawer__facts-grid dt {
  flex: 0 0 auto;
  color: var(--th-muted);
  font-size: 10.5px;
  line-height: 1.5;
}

.qa-document-drawer__facts-grid dd {
  min-width: 0;
  margin: 0;
  color: var(--th-ink);
  font-size: 12.5px;
  line-height: 1.55;
  overflow-wrap: anywhere;
}

.qa-document-drawer__description {
  padding: 0 14px 12px;
  color: var(--th-ink-soft);
  font-size: 12.5px;
  line-height: 1.8;
  white-space: pre-wrap;
  overflow-wrap: anywhere;
}

.qa-document-drawer__description:not(:last-child) {
  border-bottom: 0;
}

.qa-document-drawer__description h3 {
  margin: 0 0 5px;
  color: var(--th-muted);
  font-size: 10.5px;
  font-weight: 500;
}

.qa-document-drawer__description p {
  margin: 0;
}

.qa-document-drawer__file {
  display: flex;
  align-items: center;
  gap: 10px;
  margin: 0 14px 14px;
  padding: 10px 12px;
  border: 1px solid var(--th-line);
  border-radius: 9px;
  background: var(--th-panel);
}

.qa-document-drawer__file-icon {
  display: grid;
  width: 36px;
  height: 40px;
  flex: 0 0 36px;
  place-items: center;
  border-radius: 9px;
  background: var(--qa-doc-soft);
  color: var(--qa-doc-accent);
  font-size: 18px;
}

.qa-document-drawer__file strong {
  display: block;
  color: var(--th-ink);
  font-size: 12.5px;
  font-weight: 600;
  overflow-wrap: anywhere;
}

.qa-document-drawer__file p {
  margin: 3px 0 0;
  color: var(--th-muted);
  font-size: 10.5px;
}

.qa-document-drawer__empty {
  padding: 80px 20px;
}

@media (min-width: 760px) {
  .qa-document-drawer__facts-grid {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }
}

@media (min-width: 1100px) {
  .qa-document-drawer__facts-grid {
    grid-template-columns: repeat(4, minmax(0, 1fr));
  }
}

@media (max-width: 480px) {
  .qa-document-drawer__body {
    padding: 17px 16px 24px;
  }

  .qa-document-drawer__facts-grid {
    grid-template-columns: 1fr;
  }
}
</style>
