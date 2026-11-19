<script setup lang="ts">
import { computed } from 'vue';
import { FileViewer } from '@file-viewer/vue3';
import type { FileViewerOptions } from '@file-viewer/vue3';
import { configuredFileViewerRenderers } from 'virtual:file-viewer-renderers';
import '@file-viewer/vue3/dist/file-viewer3.css';

defineOptions({ name: 'AttachmentOfficePreview' });

const props = defineProps<{
  file: File;
  dark: boolean;
}>();

const emit = defineEmits<{
  loaded: [];
  failed: [message?: string];
}>();

const options = computed<FileViewerOptions>(() => ({
  // 虚拟模块按具体 DOM 容器类型生成渲染器，组件声明使用默认容器泛型；运行时结构一致。
  renderers: configuredFileViewerRenderers as FileViewerOptions['renderers'],
  rendererMode: 'replace' as const,
  theme: (props.dark ? 'dark' : 'light') as 'dark' | 'light',
  locale: 'zh-CN',
  styleIsolation: 'shadow' as const,
  ui: { density: 'compact' as const },
  toolbar: { position: 'top' as const }
}));
</script>

<template>
  <div class="attachment-office-preview">
    <FileViewer
      :file="props.file"
      :options="options"
      @load-complete="emit('loaded')"
      @error="message => emit('failed', message)"
    />
  </div>
</template>

<style scoped>
.attachment-office-preview {
  width: 100%;
  height: 100%;
  min-height: 0;
}
</style>
