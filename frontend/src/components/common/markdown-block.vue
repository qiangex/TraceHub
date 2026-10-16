<script setup lang="ts">
import { computed } from 'vue';
import DOMPurify from 'dompurify';
import { marked } from 'marked';

/**
 * Markdown 渲染。
 *
 * 描述由人录入，但仍按不可信内容处理：先 parse 再 sanitize，
 * 避免有人贴一段带脚本的文本把别人的登录态带走。
 */
defineOptions({
  name: 'MarkdownBlock'
});

const props = defineProps<{ source: string }>();

marked.setOptions({ gfm: true, breaks: true });

const html = computed(() => DOMPurify.sanitize(marked.parse(props.source, { async: false })));
</script>

<template>
  <!-- html 已经过 DOMPurify 过滤，这里渲染的是安全内容 -->
  <!-- eslint-disable-next-line vue/no-v-html -->
  <div class="md-body" v-html="html" />
</template>

<style scoped>
/* Markdown 产出的标签挂不上工具类，这里统一给它们定义版式 */
.md-body :deep() {
  font-size: 13.5px;
  line-height: 1.75;
  color: var(--th-ink-soft);
  word-break: break-word;
}

.md-body :deep(> :first-child) {
  margin-top: 0;
}

.md-body :deep(> :last-child) {
  margin-bottom: 0;
}

.md-body :deep(p) {
  margin: 0 0 10px;
}

.md-body :deep(h1),
.md-body :deep(h2),
.md-body :deep(h3),
.md-body :deep(h4) {
  margin: 16px 0 8px;
  font-size: 14px;
  font-weight: 600;
  color: var(--th-ink);
}

.md-body :deep(ul),
.md-body :deep(ol) {
  margin: 0 0 10px;
  padding-left: 20px;
}

.md-body :deep(li) {
  margin: 2px 0;
}

.md-body :deep(a) {
  color: rgb(var(--primary-color));
  text-decoration: underline;
}

.md-body :deep(code) {
  padding: 1px 5px;
  border-radius: 4px;
  background: var(--th-sunken);
  font-family: var(--font-family-mono, ui-monospace, monospace);
  font-size: 12px;
  color: var(--th-ink);
}

.md-body :deep(pre) {
  margin: 0 0 10px;
  padding: 10px 12px;
  border-radius: 8px;
  background: var(--th-sunken);
  overflow-x: auto;
}

.md-body :deep(pre code) {
  padding: 0;
  background: none;
}

.md-body :deep(blockquote) {
  margin: 0 0 10px;
  padding: 4px 12px;
  border-left: 3px solid var(--th-line);
  color: var(--th-muted);
}

.md-body :deep(table) {
  width: 100%;
  margin: 0 0 10px;
  border-collapse: collapse;
  font-size: 12.5px;
}

.md-body :deep(th),
.md-body :deep(td) {
  padding: 6px 10px;
  border: 1px solid var(--th-line);
  text-align: left;
}

.md-body :deep(th) {
  background: var(--th-sunken);
  font-weight: 600;
  color: var(--th-ink-soft);
}

.md-body :deep(hr) {
  margin: 14px 0;
  border: 0;
  border-top: 1px solid var(--th-line);
}

.md-body :deep(img) {
  max-width: 100%;
  border-radius: 8px;
}
</style>
