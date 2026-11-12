<script setup lang="ts">
import { computed, ref, watch } from 'vue';

defineOptions({
  name: 'SearchDocumentSnippet'
});

const props = defineProps<{
  hit: Api.Library.DocumentHit | null;
  locatorLabel: string;
  query?: string;
}>();

const expanded = ref(false);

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

const hasMatch = computed(() => highlightedSnippet.value.some(part => part.matched));
const showToggle = computed(() => (props.hit?.snippet?.length ?? 0) > 260);

watch([() => props.hit?.snippet, () => props.query], () => {
  expanded.value = false;
});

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
</script>

<template>
  <section v-if="hit?.snippet" class="search-document-snippet">
    <header class="search-document-snippet__head">
      <span>命中片段</span>
      <span v-if="locatorLabel" class="search-document-snippet__locator">{{ locatorLabel }}</span>
    </header>
    <blockquote
      class="search-document-snippet__quote"
      :class="{ 'search-document-snippet__quote--clamped': showToggle && !expanded }"
    >
      <template v-for="(part, index) in highlightedSnippet" :key="index">
        <mark v-if="part.matched">{{ part.text }}</mark>
        <template v-else>{{ part.text }}</template>
      </template>
    </blockquote>
    <p v-if="!hasMatch && hit.match_type === 'semantic'" class="search-document-snippet__note">
      该片段由语义相似度召回，未包含检索词原文，请以原文核对。
    </p>
    <button
      v-if="showToggle"
      type="button"
      class="search-document-snippet__toggle"
      @click="expanded = !expanded"
    >
      {{ expanded ? '收起片段' : '展开完整片段' }}
      <SvgIcon :icon="expanded ? 'mdi:chevron-up' : 'mdi:chevron-down'" />
    </button>
  </section>
</template>

<style src="@/styles/pages/search/search-document-snippet.css"></style>

