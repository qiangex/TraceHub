<script setup lang="ts">
import { computed } from 'vue';
import { formatLocator, libraryCategoryLabel } from '@/constants/library';

defineOptions({ name: 'QaDocumentItem' });

const props = defineProps<{ hit: Api.Library.DocumentHit }>();
const emit = defineEmits<{ open: [hit: Api.Library.DocumentHit] }>();

const matchLabel = computed(() => {
  if (props.hit.match_type === 'title') return '标题命中';
  if (props.hit.match_type === 'filename') return '文件名命中';
  if (props.hit.match_type === 'semantic') return '语义命中';
  return '正文命中';
});
</script>

<template>
  <button type="button" class="qa-document-item" @click="emit('open', hit)">
    <span class="qa-document-icon">
      <SvgIcon icon="mdi:file-document-outline" />
    </span>
    <span class="qa-document-main">
      <span class="qa-document-title-row">
        <strong>{{ hit.document.title }}</strong>
        <NTag size="tiny" type="info" :bordered="false">
          V{{ hit.version?.version_no ?? '?' }}
        </NTag>
        <span class="qa-document-match">{{ matchLabel }}</span>
        <NTag v-if="hit.ocr_used" size="tiny" type="warning" :bordered="false">OCR</NTag>
      </span>
      <span class="qa-document-meta">
        {{ hit.document.project?.name ?? '未归类项目' }} · {{ libraryCategoryLabel(hit.document.category) }}
        <template v-if="formatLocator(hit.locator)"> · {{ formatLocator(hit.locator) }}</template>
      </span>
      <span v-if="hit.snippet" class="qa-document-snippet">{{ hit.snippet }}</span>
    </span>
    <SvgIcon icon="mdi:arrow-right" class="qa-document-arrow" />
  </button>
</template>

<style scoped>
.qa-document-item {
  display: flex;
  width: 100%;
  min-width: 0;
  cursor: pointer;
  align-items: flex-start;
  gap: 11px;
  padding: 13px 14px;
  border: 1px solid var(--qa-line);
  border-radius: 10px;
  background: var(--qa-surface-solid);
  text-align: left;
  transition:
    border-color 160ms ease,
    background 160ms ease,
    transform 160ms ease;
}

.qa-document-item:hover {
  border-color: var(--qa-accent-line);
  background: var(--qa-hover);
  transform: translateY(-1px);
}

.qa-document-icon {
  display: grid;
  width: 32px;
  height: 36px;
  flex: 0 0 auto;
  place-items: center;
  border: 1px solid var(--qa-accent-line);
  border-radius: 7px;
  background: var(--qa-accent-soft);
  color: var(--qa-accent);
  font-size: 17px;
}

.qa-document-main {
  display: flex;
  min-width: 0;
  flex: 1;
  flex-direction: column;
  gap: 3px;
}

.qa-document-title-row {
  display: flex;
  min-width: 0;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
}

.qa-document-title-row strong {
  overflow: hidden;
  max-width: 100%;
  color: var(--qa-ink);
  font-size: 12.5px;
  font-weight: 650;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.qa-document-match,
.qa-document-meta {
  color: var(--qa-muted);
  font-size: 10px;
}

.qa-document-snippet {
  display: -webkit-box;
  overflow: hidden;
  color: var(--qa-ink-soft);
  font-size: 11px;
  line-height: 1.55;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
}

.qa-document-arrow {
  flex: 0 0 auto;
  margin-top: 7px;
  color: var(--qa-muted);
  font-size: 15px;
}
</style>
