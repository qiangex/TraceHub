<script setup lang="ts">
import { computed } from 'vue';
import { formatLocator, libraryCategoryLabel } from '@/constants/library';

defineOptions({ name: 'QaDocumentItem' });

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
  <button type="button" class="qa-document-item" @click="emit('open', hit)">
    <span class="qa-document-item__icon">
      <SvgIcon icon="mdi:file-document-outline" />
    </span>

    <span class="qa-document-item__info">
      <span class="qa-document-item__top">
        <strong>{{ hit.document.title }}</strong>
        <span class="qa-document-item__version">V{{ hit.version?.version_no ?? '?' }}</span>
        <span v-if="hit.ocr_used" class="qa-document-item__ocr">OCR</span>
        <span v-if="hit.duplicate_count" class="qa-document-item__duplicate">
          另有 {{ hit.duplicate_count }} 份相同文件
        </span>
      </span>

      <span class="qa-document-item__meta">
        {{ hit.document.project?.name ?? '未归类项目' }}
        <i />
        {{ libraryCategoryLabel(hit.document.category) }}
        <template v-if="formatLocator(hit.locator)">
          <i />
          {{ formatLocator(hit.locator) }}
        </template>
      </span>
    </span>

    <span class="qa-document-item__excerpt">
      <span class="qa-document-item__match">{{ matchLabel }}</span>
      <span class="qa-document-item__snippet">
        {{ hit.snippet || '该资料在标题或文件信息中命中，进入详情可查看原文。' }}
      </span>
    </span>

    <SvgIcon class="qa-document-item__arrow" icon="mdi:chevron-right" />
  </button>
</template>

<style scoped>
.qa-document-item {
  display: grid;
  width: 100%;
  min-width: 0;
  align-items: center;
  gap: 14px;
  grid-template-columns: 42px minmax(220px, 0.9fr) minmax(280px, 1.3fr) 16px;
  padding: 11px 16px;
  border: 0;
  background: transparent;
  color: inherit;
  font: inherit;
  text-align: left;
  cursor: pointer;
  transition:
    background-color 160ms ease,
    box-shadow 160ms ease;
}

.qa-document-item:hover {
  background: color-mix(in srgb, var(--qa-doc-soft) 52%, transparent);
  box-shadow: inset 3px 0 var(--qa-doc-accent);
}

.qa-document-item:focus-visible {
  outline: 2px solid var(--qa-doc-accent);
  outline-offset: -2px;
}

.qa-document-item__icon {
  display: grid;
  width: 40px;
  height: 44px;
  place-items: center;
  border-radius: 11px;
  background: var(--qa-doc-soft);
  color: var(--qa-doc-accent);
  font-size: 19px;
}

.qa-document-item__info,
.qa-document-item__excerpt {
  display: flex;
  min-width: 0;
  flex-direction: column;
}

.qa-document-item__info {
  gap: 5px;
}

.qa-document-item__top {
  display: flex;
  min-width: 0;
  flex-wrap: wrap;
  align-items: center;
  gap: 5px;
}

.qa-document-item__top strong {
  min-width: 0;
  overflow: hidden;
  color: var(--th-ink);
  font-size: var(--qa-font-item);
  font-weight: 620;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.qa-document-item__version,
.qa-document-item__ocr,
.qa-document-item__duplicate {
  flex: 0 0 auto;
  padding: 2px 6px;
  border-radius: 5px;
  background: var(--qa-doc-soft);
  color: var(--qa-doc-accent);
  font-size: var(--qa-font-label);
  line-height: 1.5;
}

.qa-document-item__ocr {
  background: var(--th-warn-soft);
  color: var(--th-warn);
}

.qa-document-item__duplicate {
  background: var(--th-sunken);
  color: var(--th-muted);
  font-weight: 500;
}

.qa-document-item__meta {
  display: flex;
  min-width: 0;
  flex-wrap: wrap;
  align-items: center;
  gap: 5px;
  color: var(--th-muted);
  font-size: var(--qa-font-meta);
}

.qa-document-item__meta i {
  width: 3px;
  height: 3px;
  border-radius: 50%;
  background: currentColor;
  opacity: 0.45;
}

.qa-document-item__excerpt {
  align-items: flex-start;
  gap: 6px;
  padding-left: 14px;
  border-left: 3px solid color-mix(in srgb, var(--qa-doc-accent) 24%, var(--th-line));
}

.qa-document-item__match {
  display: inline-flex;
  align-items: center;
  align-self: flex-start;
  padding: 2px 7px;
  border-radius: 999px;
  background: var(--qa-doc-soft);
  color: var(--qa-doc-accent);
  font-size: var(--qa-font-label);
  font-weight: 600;
}

.qa-document-item__snippet {
  display: -webkit-box;
  overflow: hidden;
  color: var(--th-ink-soft);
  font-size: var(--qa-font-body);
  line-height: 1.75;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
}

.qa-document-item__arrow {
  color: var(--th-muted);
  font-size: 14px;
  transition:
    color 160ms ease,
    transform 160ms ease;
}

.qa-document-item:hover .qa-document-item__arrow {
  color: var(--qa-doc-accent);
  transform: translateX(2px);
}

@media (max-width: 780px) {
  .qa-document-item {
    align-items: start;
    gap: 10px;
    grid-template-columns: 40px minmax(0, 1fr) 14px;
    padding: 11px;
  }

  .qa-document-item__excerpt {
    padding-top: 2px;
    padding-left: 0;
    border-left: 0;
    grid-column: 2 / 4;
  }
}

@media (max-width: 640px) {
  .qa-document-item {
    grid-template-columns: 36px minmax(0, 1fr);
  }

  .qa-document-item__icon {
    width: 36px;
    height: 40px;
  }

  .qa-document-item__top strong {
    white-space: normal;
  }

  .qa-document-item__excerpt {
    grid-column: 2;
  }

  .qa-document-item__arrow {
    display: none;
  }
}
</style>
