<script setup lang="ts">
import { computed, defineAsyncComponent, onBeforeUnmount, onErrorCaptured, ref, watch } from 'vue';
import { useThemeStore } from '@/store/modules/theme';
import {
  downloadAttachment,
  downloadOpsAttachment,
  fetchAttachmentPreview,
  fetchOpsAttachmentPreview
} from '@/service/api';
import { downloadBlob } from '@/utils/common';
import { formatOpsFileSize } from '@/utils/ops';
import { attachmentRenderer } from '@/utils/preview';

defineOptions({
  name: 'AttachmentPreviewDialog'
});

const AttachmentOfficePreview = defineAsyncComponent(() => import('./attachment-office-preview.vue'));

type AttachmentSource = 'ledger' | 'ops';
type PreviewTarget = Api.Attachment.ListItem | Api.Ops.Attachment;

/** 附件预览只处理后端允许的安全类型，其他格式一律引导下载。 */
const props = withDefaults(
  defineProps<{
    attachment: PreviewTarget | null;
    source?: AttachmentSource;
  }>(),
  {
    source: 'ledger'
  }
);
const visible = defineModel<boolean>('visible', { required: true });
const themeStore = useThemeStore();

const loading = ref(false);
const errorMessage = ref('');
const kind = ref<ReturnType<typeof attachmentRenderer>>(null);
const objectUrl = ref('');
const pdfBlob = ref<Blob | null>(null);
const textContent = ref('');
const officeFile = ref<File | null>(null);
const officeReady = ref(false);
const tallPreview = computed(() => ['office', 'pdf', 'text', 'csv', 'markdown'].includes(kind.value ?? ''));

const PREVIEW_TEXT_LIMIT = 500_000;
let officeTimer: ReturnType<typeof setTimeout> | null = null;
let loadVersion = 0;

watch(
  () => [visible.value, props.attachment?.id] as const,
  ([open]) => {
    if (open) void load();
    else loadVersion += 1;
  },
  { immediate: true }
);

function loadPreview(id: number) {
  return props.source === 'ops' ? fetchOpsAttachmentPreview(id) : fetchAttachmentPreview(id);
}

function loadDownload(id: number) {
  return props.source === 'ops' ? downloadOpsAttachment(id) : downloadAttachment(id);
}

async function load() {
  const version = ++loadVersion;
  const target = props.attachment;
  if (!target) return;
  const nextKind = attachmentRenderer(target.content_type);
  resetPreview();
  if (!nextKind) {
    errorMessage.value = '该文件类型不支持在线预览，请下载查看。';
    return;
  }

  kind.value = nextKind;
  if (nextKind === 'office') {
    void import('./attachment-office-preview.vue').catch(() => {
      // 预加载失败时由异步组件的错误处理兜底。
    });
  }
  loading.value = true;
  try {
    const { data, error } = await loadPreview(target.id);
    if (version !== loadVersion || !visible.value) return;
    if (error || !data) {
      errorMessage.value = '附件预览加载失败，请稍后重试或下载查看。';
      loading.value = false;
      return;
    }

    if (nextKind === 'text' || nextKind === 'csv' || nextKind === 'markdown') {
      textContent.value = decodePreviewText(await data.arrayBuffer(), nextKind === 'markdown');
      if (version !== loadVersion || !visible.value) return;
      loading.value = false;
    } else if (nextKind === 'image') {
      objectUrl.value = URL.createObjectURL(data);
      loading.value = false;
    } else if (nextKind === 'pdf') {
      pdfBlob.value = data;
      loading.value = false;
    } else {
      officeFile.value = new File([data], target.filename, {
        type: target.content_type ?? 'application/octet-stream'
      });
      loading.value = false;
      startOfficeTimer();
    }
  } catch {
    if (version !== loadVersion || !visible.value) return;
    errorMessage.value = '附件预览加载失败，请稍后重试或下载查看。';
    loading.value = false;
  }
}

/** 文本优先按 UTF-8 解码，出现替换字符时回退到 GB18030。 */
function decodePreviewText(buffer: ArrayBuffer, markdown: boolean) {
  let text = new TextDecoder('utf-8').decode(buffer);
  if (text.includes('\uFFFD')) {
    try {
      text = new TextDecoder('gb18030').decode(buffer);
    } catch {
      // 浏览器不支持 GB18030 时保留 UTF-8 结果。
    }
  }
  if (markdown || text.length <= PREVIEW_TEXT_LIMIT) return text;
  return `${text.slice(0, PREVIEW_TEXT_LIMIT)}\n\n……内容过长，仅展示前 ${PREVIEW_TEXT_LIMIT} 个字符，请下载查看完整文件。`;
}

function startOfficeTimer() {
  stopOfficeTimer();
  officeTimer = setTimeout(() => {
    if (!officeFile.value || errorMessage.value) return;
    errorMessage.value = 'Office 预览加载超时，请下载后查看。';
  }, 45_000);
}

function stopOfficeTimer() {
  if (officeTimer) clearTimeout(officeTimer);
  officeTimer = null;
}

function handleOfficeLoaded() {
  stopOfficeTimer();
  officeReady.value = true;
  loading.value = false;
}

function handleOfficeFailed(message?: string) {
  stopOfficeTimer();
  officeReady.value = false;
  loading.value = false;
  errorMessage.value = message ? `Office 预览失败：${message}` : 'Office 预览失败，请下载后查看。';
}

function handleAfterLeave() {
  if (visible.value) return;
  clearPreview();
}

onErrorCaptured(() => {
  if (kind.value !== 'office') return;
  stopOfficeTimer();
  loading.value = false;
  errorMessage.value = 'Office 预览组件加载失败，请下载后查看。';
  return false;
});

function resetPreview() {
  stopOfficeTimer();
  if (objectUrl.value) {
    URL.revokeObjectURL(objectUrl.value);
  }
  objectUrl.value = '';
  pdfBlob.value = null;
  textContent.value = '';
  officeFile.value = null;
  officeReady.value = false;
  kind.value = null;
  errorMessage.value = '';
  loading.value = false;
}

function clearPreview() {
  loadVersion += 1;
  resetPreview();
}

async function download() {
  if (!props.attachment) return;
  const { blob, filename } = await loadDownload(props.attachment.id);
  if (blob) downloadBlob(blob, filename ?? props.attachment.filename);
}

onBeforeUnmount(clearPreview);
</script>

<template>
  <PreviewDialogShell
    v-model:visible="visible"
    :title="props.attachment?.filename ?? '附件预览'"
    :size-text="props.attachment ? formatOpsFileSize(props.attachment.size) : ''"
    :tall="tallPreview"
    @closed="handleAfterLeave"
  >
    <div class="attachment-preview__stage" :class="{ 'is-tall': tallPreview }">
      <NEmpty v-if="errorMessage" :description="errorMessage">
        <template #extra>
          <NButton size="small" :disabled="!props.attachment" @click="download">下载附件</NButton>
        </template>
      </NEmpty>
      <img
        v-else-if="kind === 'image' && objectUrl"
        class="attachment-preview__image"
        :src="objectUrl"
        :alt="props.attachment?.filename ?? '附件图片'"
      />
      <PdfDocumentPreview v-else-if="kind === 'pdf' && pdfBlob" :blob="pdfBlob" />
      <MarkdownBlock
        v-else-if="kind === 'markdown'"
        class="attachment-preview__markdown"
        :source="textContent"
      />
      <pre v-else-if="kind === 'text' || kind === 'csv'" class="attachment-preview__text">{{ textContent }}</pre>
      <div v-else-if="kind === 'office' && officeFile" class="attachment-preview__office">
        <AttachmentOfficePreview
          :file="officeFile"
          :dark="themeStore.darkMode"
          @loaded="handleOfficeLoaded"
          @failed="handleOfficeFailed"
        />
        <Transition name="attachment-preview-fade">
          <div
            v-if="!officeReady && !errorMessage"
            class="attachment-preview__office-loading"
            role="status"
            aria-live="polite"
          >
            <NSpin size="small" />
            <span>正在打开文档…</span>
          </div>
        </Transition>
      </div>
      <div v-else-if="!loading && !errorMessage" class="attachment-preview__placeholder">
        <SvgIcon icon="mdi:file-eye-outline" />
        <span>正在准备预览</span>
      </div>
    </div>
  </PreviewDialogShell>
</template>

<style scoped>
.attachment-preview__stage {
  display: flex;
  min-height: 180px;
  max-height: calc(100vh - 250px);
  flex-direction: column;
  align-items: stretch;
  overflow: auto;
  border: 1px solid var(--th-line);
  border-radius: 9px;
  padding: 12px;
  background: var(--th-sunken);
}

.attachment-preview__stage.is-tall {
  height: 100%;
  min-height: 0;
  max-height: none;
  flex: 1 1 auto;
}

.attachment-preview__markdown {
  width: 100%;
  min-width: 0;
  max-width: 100%;
  align-self: flex-start;
  overflow-x: auto;
}

.attachment-preview__image {
  display: block;
  margin: 0 auto;
  max-width: 100%;
  max-height: calc(100vh - 280px);
  object-fit: contain;
}

.attachment-preview__stage.is-tall .attachment-preview__image {
  max-height: 100%;
}

.attachment-preview__office {
  position: relative;
  width: 100%;
  height: calc(100vh - 280px);
  min-height: 360px;
  overflow: hidden;
  border-radius: 7px;
  background: var(--th-panel);
}

.attachment-preview__stage.is-tall .attachment-preview__office {
  height: auto;
  min-height: 0;
  max-height: none;
  flex: 1 1 auto;
}

.attachment-preview__text {
  width: 100%;
  max-height: calc(100vh - 280px);
  margin: 0;
  overflow: auto;
  color: var(--th-ink-soft);
  font-family: var(--font-family-mono, ui-monospace, monospace);
  font-size: 11px;
  line-height: 1.7;
  white-space: pre-wrap;
}

.attachment-preview__stage.is-tall .attachment-preview__text {
  height: auto;
  max-height: none;
  flex: 1 1 auto;
}

.attachment-preview__office-loading {
  position: absolute;
  z-index: 2;
  inset: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-direction: column;
  gap: 10px;
  border-radius: 7px;
  background: var(--th-panel);
  color: var(--th-muted);
  font-size: 11px;
}

.attachment-preview__placeholder {
  display: flex;
  min-height: 156px;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 7px;
  color: var(--th-muted);
  font-size: 11px;
}

.attachment-preview__placeholder svg {
  font-size: 24px;
}

.attachment-preview-fade-enter-active,
.attachment-preview-fade-leave-active {
  transition: opacity 0.15s ease;
}

.attachment-preview-fade-enter-from,
.attachment-preview-fade-leave-to {
  opacity: 0;
}
</style>
