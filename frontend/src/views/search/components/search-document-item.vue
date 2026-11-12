<script setup lang="ts">
import { computed } from 'vue';
import { formatLocator, libraryCategoryLabel } from '@/constants/library';

defineOptions({ name: 'SearchDocumentItem' });

const props = defineProps<{ hit: Api.Library.DocumentHit }>();
const emit = defineEmits<{ open: [hit: Api.Library.DocumentHit] }>();

const matchLabel = computed(() => {
  if (props.hit.match_type === 'title') return '标题包含检索词';
  if (props.hit.match_type === 'filename') return '文件名包含检索词';
  if (props.hit.match_type === 'semantic') return '语义相近';
  return '正文包含检索词';
});
</script>

<template>
  <button type="button" class="search-document-item" @click="emit('open', hit)">
    <span class="search-document-item__icon">
      <SvgIcon icon="mdi:file-document-outline" />
    </span>

    <span class="search-document-item__info">
      <span class="search-document-item__top">
        <strong>{{ hit.document.title }}</strong>
        <span class="search-document-item__version">V{{ hit.version?.version_no ?? '?' }}</span>
        <span v-if="hit.ocr_used" class="search-document-item__ocr">OCR</span>
        <span v-if="hit.duplicate_count" class="search-document-item__duplicate">
          另有 {{ hit.duplicate_count }} 份相同文件
        </span>
      </span>

      <span class="search-document-item__meta">
        {{ hit.document.project?.name ?? '未归类项目' }}
        <i />
        {{ libraryCategoryLabel(hit.document.category) }}
        <template v-if="formatLocator(hit.locator)">
          <i />
          {{ formatLocator(hit.locator) }}
        </template>
      </span>
    </span>

    <span class="search-document-item__excerpt">
      <span class="search-document-item__match">{{ matchLabel }}</span>
      <span class="search-document-item__snippet">
        {{ hit.snippet || '该资料在标题或文件信息中命中，进入详情可查看原文。' }}
      </span>
    </span>

    <SvgIcon class="search-document-item__arrow" icon="mdi:chevron-right" />
  </button>
</template>

<style src="@/styles/pages/search/search-document-item.css"></style>

