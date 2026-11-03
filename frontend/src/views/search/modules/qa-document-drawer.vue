<script setup lang="ts">
import { computed, ref, watch } from 'vue';
import { useLoading } from '@sa/hooks';
import { formatFileSize, formatLocator, libraryCategoryLabel } from '@/constants/library';
import { fetchLibraryDocument } from '@/service/api';
import { formatDateTime } from '@/utils/common';

defineOptions({
  name: 'QaDocumentDrawer'
});

const props = defineProps<{
  hit: Api.Library.DocumentHit | null;
}>();

const visible = defineModel<boolean>('visible', { required: true });

const { loading, startLoading, endLoading } = useLoading();
const detail = ref<Api.Library.Detail | null>(null);
const previewVisible = ref(false);
let requestSeq = 0;

const documentId = computed(() => props.hit?.document.id ?? null);
const versionId = computed(() => props.hit?.version?.id ?? null);
const document = computed(() => detail.value ?? props.hit?.document ?? null);
const version = computed(
  () =>
    detail.value?.versions.find(item => item.id === versionId.value) ??
    detail.value?.current_version ??
    props.hit?.version ??
    null
);
const locatorLabel = computed(() => formatLocator(props.hit?.locator));
const matchLabel = computed(() => {
  if (props.hit?.match_type === 'title') return '标题命中';
  if (props.hit?.match_type === 'filename') return '文件名命中';
  if (props.hit?.match_type === 'semantic') return '语义命中';
  return '正文命中';
});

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
</script>

<template>
  <NDrawer v-model:show="visible" placement="right" width="min(900px, 100vw)">
    <NDrawerContent :native-scrollbar="false" :body-content-style="{ padding: 0 }" closable>
      <template #header>
        <div class="qa-document-drawer__title">
          <span>资料命中</span>
          <span v-if="version" class="qa-document-drawer__version">V{{ version.version_no }}</span>
        </div>
      </template>

      <div class="qa-document-drawer">
        <NSpin :show="loading" class="block">
          <div v-if="document" class="qa-document-drawer__body">
            <div class="qa-document-drawer__badges">
              <span class="qa-document-drawer__match">{{ matchLabel }}</span>
              <span>{{ libraryCategoryLabel(document.category) }}</span>
              <span v-if="hit?.ocr_used" class="qa-document-drawer__ocr">OCR</span>
            </div>

            <div class="qa-document-drawer__heading">
              <h2>{{ document.title }}</h2>
              <button
                type="button"
                class="qa-document-drawer__source-link"
                @click="previewVisible = true"
              >
                <SvgIcon icon="mdi:file-eye-outline" />
                查看原文
              </button>
            </div>
            <p class="qa-document-drawer__meta">
              {{ document.project?.name ?? '未归类项目' }}
              <template v-if="locatorLabel"> · {{ locatorLabel }}</template>
              <template v-if="version?.original_filename"> · {{ version.original_filename }}</template>
            </p>

            <section v-if="hit?.snippet" class="qa-document-drawer__section">
              <h3>命中片段</h3>
              <blockquote>{{ hit.snippet }}</blockquote>
            </section>

            <section class="qa-document-drawer__section qa-document-drawer__section--facts">
              <h3>基本信息</h3>
              <dl class="qa-document-drawer__facts">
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
                  <dd>{{ document.current_version ? `V${document.current_version.version_no}` : '暂无' }}</dd>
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
            </section>

            <section v-if="document.description" class="qa-document-drawer__section">
              <h3>资料说明</h3>
              <p class="qa-document-drawer__description">{{ document.description }}</p>
            </section>

            <section v-if="version" class="qa-document-drawer__section">
              <h3>版本文件</h3>
              <div class="qa-document-drawer__file">
                <span class="qa-document-drawer__file-icon">
                  <SvgIcon icon="mdi:file-document-outline" />
                </span>
                <div>
                  <strong>{{ version.original_filename }}</strong>
                  <p>
                    {{ version.extension.replace('.', '').toUpperCase() }} · {{ formatFileSize(version.size) }}
                    <template v-if="version.uploader"> · {{ version.uploader.display_name }}</template>
                  </p>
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
}

.dark .qa-document-drawer,
.dark .qa-document-drawer__title {
  --qa-accent-soft: rgb(37 99 235 / 0.12);
  --qa-accent-line: rgb(96 165 250 / 0.28);
  --qa-doc-accent: #4fd1c5;
  --qa-doc-soft: rgb(79 209 197 / 0.1);
}

.qa-document-drawer__title {
  display: flex;
  align-items: center;
  gap: 8px;
  color: var(--th-ink);
  font-size: 15px;
  font-weight: 600;
}

.qa-document-drawer__version {
  padding: 1px 7px;
  border-radius: 5px;
  background: var(--qa-doc-soft);
  color: var(--qa-doc-accent);
  font-size: 11px;
  font-weight: 600;
}

.qa-document-drawer {
  min-height: 100%;
  background: var(--th-panel);
}

.qa-document-drawer__body {
  padding: 20px 22px 28px;
}

.qa-document-drawer__badges {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
  color: var(--th-muted);
  font-size: 11px;
}

.qa-document-drawer__badges > span {
  padding: 2px 8px;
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
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  margin: 11px 0 0;
  gap: 14px;
}

.qa-document-drawer h2 {
  flex: 1;
  min-width: 0;
  margin: 0;
  color: var(--th-ink);
  font-size: 21px;
  font-weight: 650;
  letter-spacing: -0.02em;
  line-height: 1.45;
  overflow-wrap: anywhere;
}

.qa-document-drawer__source-link {
  display: inline-flex;
  flex: 0 0 auto;
  align-items: center;
  gap: 4px;
  padding: 3px 0;
  border: 0;
  background: transparent;
  color: var(--qa-doc-accent);
  font: inherit;
  font-size: 12.5px;
  font-weight: 600;
  cursor: pointer;
  text-decoration: underline;
  text-underline-offset: 3px;
}

.qa-document-drawer__source-link:focus-visible {
  outline: 2px solid var(--qa-doc-accent);
  outline-offset: 2px;
  border-radius: 3px;
}

.qa-document-drawer__meta {
  margin: 6px 0 0;
  color: var(--th-muted);
  font-size: 11.5px;
  line-height: 1.7;
  overflow-wrap: anywhere;
}

.qa-document-drawer__section {
  margin-top: 22px;
}

.qa-document-drawer__section h3 {
  margin: 0 0 9px;
  color: var(--th-ink);
  font-size: 13.5px;
  font-weight: 600;
}

.qa-document-drawer__section--facts {
  margin-top: 18px;
}

.qa-document-drawer__section--facts h3 {
  margin-bottom: 7px;
}

.qa-document-drawer blockquote {
  margin: 0;
  padding: 13px 15px;
  border-left: 3px solid var(--qa-doc-accent);
  border-radius: 0 10px 10px 0;
  background: color-mix(in srgb, var(--qa-doc-soft) 48%, var(--th-panel));
  color: var(--th-ink-soft);
  font-size: 12.5px;
  line-height: 1.8;
  white-space: pre-wrap;
  overflow-wrap: anywhere;
}

.qa-document-drawer__facts {
  display: grid;
  gap: 8px 16px;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  margin: 10px 0 0;
  padding: 10px 14px;
  border: 1px solid var(--th-line);
  border-radius: 10px;
  background: var(--th-sunken);
}

.qa-document-drawer__facts > div {
  display: flex;
  min-width: 0;
  align-items: baseline;
  gap: 7px;
}

.qa-document-drawer__facts dt {
  flex: 0 0 auto;
  color: var(--th-muted);
  font-size: 10.5px;
  line-height: 1.5;
}

.qa-document-drawer__facts dd {
  min-width: 0;
  margin: 0;
  color: var(--th-ink);
  font-size: 12.5px;
  line-height: 1.55;
  overflow-wrap: anywhere;
}

.qa-document-drawer__description {
  margin: 0;
  color: var(--th-ink-soft);
  font-size: 12.5px;
  line-height: 1.8;
  white-space: pre-wrap;
  overflow-wrap: anywhere;
}

.qa-document-drawer__file {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 12px;
  border: 1px solid var(--th-line);
  border-radius: 11px;
  background: var(--th-sunken);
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
  .qa-document-drawer__facts {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }
}

@media (min-width: 1100px) {
  .qa-document-drawer__facts {
    grid-template-columns: repeat(4, minmax(0, 1fr));
  }
}

@media (max-width: 480px) {
  .qa-document-drawer__body {
    padding: 17px 16px 24px;
  }

  .qa-document-drawer__facts {
    grid-template-columns: 1fr;
  }

}
</style>
