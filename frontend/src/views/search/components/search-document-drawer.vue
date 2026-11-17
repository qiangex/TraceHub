<script setup lang="ts">
import { computed, ref, watch } from 'vue';
import { useLoading } from '@sa/hooks';
import { formatLocator, libraryCategoryLabel } from '@/constants/library';
import { downloadLibraryVersion, fetchLibraryDocumentDetail } from '@/service/api';
import SearchDocumentFacts from './search-document-facts.vue';
import SearchDocumentSnippet from './search-document-snippet.vue';

defineOptions({
  name: 'SearchDocumentDrawer'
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
let requestSeq = 0;

const documentId = computed(() => props.hit?.document.id ?? null);
const versionId = computed(() => props.hit?.version?.id ?? null);
const documentDetail = computed(() => detail.value ?? props.hit?.document ?? null);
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
        documentDetail.value?.current_version &&
        version.value.id !== documentDetail.value.current_version.id
    )
);
const currentVersionLabel = computed(() =>
  documentDetail.value?.current_version ? `V${documentDetail.value.current_version.version_no}` : '暂无'
);

async function load() {
  if (!visible.value || !documentId.value) return;

  const seq = ++requestSeq;
  detail.value = null;
  startLoading();
  try {
    const { data, error } = await fetchLibraryDocumentDetail(documentId.value);

    if (seq === requestSeq && !error) detail.value = data ?? null;
  } finally {
    if (seq === requestSeq) endLoading();
  }
}

watch([visible, documentId, versionId], load);
</script>

<template>
  <NDrawer v-model:show="visible" placement="right" width="min(960px, 100vw)">
    <NDrawerContent
      class="search-document-drawer-theme"
      :native-scrollbar="false"
      :body-content-style="{ padding: 0 }"
      closable
    >
      <template #header>
        <div class="search-document-drawer__title">
          <span class="search-document-drawer__title-text">资料命中</span>
          <span v-if="position" class="search-document-drawer__position">
            第 {{ position.index }} / {{ position.total }} 份
          </span>
          <span v-if="version" class="search-document-drawer__version">V{{ version.version_no }}</span>
          <div v-if="position && position.total > 1" class="search-document-drawer__steps">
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

      <div class="search-document-drawer">
        <NSpin :show="loading" class="block">
          <div v-if="documentDetail" class="search-document-drawer__body">
            <div class="search-document-drawer__heading">
              <div class="search-document-drawer__heading-copy">
                <div class="search-document-drawer__badges">
                  <span class="search-document-drawer__match" :title="matchHint">{{ matchLabel }}</span>
                  <span>{{ libraryCategoryLabel(documentDetail.category) }}</span>
                  <span v-if="hit?.ocr_used" class="search-document-drawer__ocr">OCR</span>
                </div>
                <h2>{{ documentDetail.title }}</h2>
                <p class="search-document-drawer__meta">
                  {{ documentDetail.project?.name ?? '未归类项目' }}
                  <template v-if="locatorLabel"> · {{ locatorLabel }}</template>
                  <template v-if="version?.original_filename"> · {{ version.original_filename }}</template>
                </p>
              </div>
            </div>

            <div class="search-document-drawer__actions">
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

            <SearchDocumentSnippet :hit="hit" :locator-label="locatorLabel" :query="query" />

            <NAlert v-if="hit?.duplicate_count" type="info" :bordered="false" class="search-document-drawer__notice">
              另有 {{ hit.duplicate_count }} 份相同文件已合并，避免把同一份内容当成多条证据。
            </NAlert>

            <NAlert
              v-if="historicalVersion"
              type="warning"
              :bordered="false"
              class="search-document-drawer__notice"
            >
              本次命中的是历史版本 V{{ version?.version_no }}，当前版本为 {{ currentVersionLabel }}。
            </NAlert>

            <SearchDocumentFacts
              :document="documentDetail"
              :version="version"
              :current-version-label="currentVersionLabel"
            />
          </div>

          <NEmpty v-else-if="!loading" class="search-document-drawer__empty" description="暂时没有拿到资料详情" />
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

<style src="@/styles/pages/search/search-document-drawer.css"></style>

