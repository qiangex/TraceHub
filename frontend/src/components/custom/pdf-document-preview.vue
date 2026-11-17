<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, ref, watch } from 'vue';
import { GlobalWorkerOptions, getDocument } from 'pdfjs-dist';
import type { PDFDocumentProxy, RenderTask } from 'pdfjs-dist';
// Vite's ?url import resolves to an asset URL and has no runtime module export.
// oxlint-disable-next-line import/default
import pdfWorker from 'pdfjs-dist/build/pdf.worker.min.mjs?url';

GlobalWorkerOptions.workerSrc = pdfWorker;

defineOptions({ name: 'PdfDocumentPreview' });

const props = withDefaults(
  defineProps<{
    blob: Blob | null;
    initialPage?: number | null;
  }>(),
  {
    initialPage: 1
  }
);

const viewer = ref<HTMLElement | null>(null);
const canvas = ref<HTMLCanvasElement | null>(null);
const loading = ref(false);
const errorMessage = ref('');
const pageNumber = ref(1);
const pageCount = ref(0);
const zoom = ref(1);

const canGoPrevious = computed(() => pageNumber.value > 1);
const canGoNext = computed(() => pageNumber.value < pageCount.value);
const zoomLabel = computed(() => `${Math.round(zoom.value * 100)}%`);

let pdf: PDFDocumentProxy | null = null;
let renderTask: RenderTask | null = null;
let loadSequence = 0;
let resizeObserver: ResizeObserver | null = null;

watch(
  () => [props.blob, props.initialPage] as const,
  () => void loadDocument(),
  { immediate: true }
);

watch([pageNumber, zoom], () => void renderPage());

function clampPage(value: number) {
  return Math.min(Math.max(1, Number(value) || 1), Math.max(1, pageCount.value));
}

async function loadDocument() {
  const sequence = ++loadSequence;
  await destroyDocument();
  errorMessage.value = '';
  pageCount.value = 0;
  pageNumber.value = 1;
  if (!props.blob) return;

  loading.value = true;
  try {
    const data = new Uint8Array(await props.blob.arrayBuffer());
    const loaded = await getDocument({ data }).promise;
    if (sequence !== loadSequence) {
      await loaded.destroy();
      return;
    }
    pdf = loaded;
    pageCount.value = loaded.numPages;
    pageNumber.value = clampPage(Number(props.initialPage ?? 1));
    await nextTick();
    setupResizeObserver();
    await renderPage();
  } catch {
    if (sequence === loadSequence) errorMessage.value = 'PDF 加载失败，请下载原文件查看。';
  } finally {
    if (sequence === loadSequence) loading.value = false;
  }
}

async function renderPage() {
  if (!pdf || !canvas.value || !viewer.value) return;
  const targetCanvas = canvas.value;
  const targetPage = clampPage(pageNumber.value);
  renderTask?.cancel();
  try {
    const page = await pdf.getPage(targetPage);
    const baseViewport = page.getViewport({ scale: 1 });
    const availableWidth = Math.max(280, viewer.value.clientWidth - 32);
    const fitScale = availableWidth / baseViewport.width;
    const viewport = page.getViewport({ scale: fitScale * zoom.value });
    const ratio = Math.max(1, window.devicePixelRatio || 1);
    targetCanvas.width = Math.floor(viewport.width * ratio);
    targetCanvas.height = Math.floor(viewport.height * ratio);
    targetCanvas.style.width = `${Math.floor(viewport.width)}px`;
    targetCanvas.style.height = `${Math.floor(viewport.height)}px`;
    renderTask = page.render({
      canvas: targetCanvas,
      viewport,
      transform: [ratio, 0, 0, ratio, 0, 0]
    });
    await renderTask.promise;
  } catch (error) {
    if (error instanceof Error && error.name === 'RenderingCancelledException') return;
    errorMessage.value = '当前页渲染失败，请切换页码或下载原文件。';
  }
}

function setupResizeObserver() {
  resizeObserver?.disconnect();
  if (!viewer.value) return;
  resizeObserver = new ResizeObserver(() => void renderPage());
  resizeObserver.observe(viewer.value);
}

function goPage(value: number) {
  pageNumber.value = clampPage(value);
}

function changeZoom(delta: number) {
  zoom.value = Math.min(2, Math.max(0.6, Number((zoom.value + delta).toFixed(1))));
}

async function destroyDocument() {
  renderTask?.cancel();
  renderTask = null;
  resizeObserver?.disconnect();
  resizeObserver = null;
  if (pdf) {
    await pdf.destroy();
    pdf = null;
  }
}

onBeforeUnmount(() => void destroyDocument());
</script>

<template>
  <div class="pdf-viewer">
    <header class="pdf-toolbar">
      <div class="pdf-toolbar__group">
        <NButton size="tiny" :disabled="!canGoPrevious" @click="goPage(pageNumber - 1)">
          <template #icon><SvgIcon icon="mdi:chevron-left" /></template>
          上一页
        </NButton>
        <span class="pdf-page-control">
          <NInputNumber
            :value="pageNumber"
            :min="1"
            :max="Math.max(1, pageCount)"
            size="tiny"
            :show-button="false"
            @update:value="value => goPage(Number(value ?? 1))"
          />
          <span>/ {{ pageCount || '-' }}</span>
        </span>
        <NButton size="tiny" :disabled="!canGoNext" @click="goPage(pageNumber + 1)">
          下一页
          <template #icon><SvgIcon icon="mdi:chevron-right" /></template>
        </NButton>
      </div>
      <div class="pdf-toolbar__group">
        <span class="pdf-zoom-label">{{ zoomLabel }}</span>
        <NButton size="tiny" quaternary :disabled="zoom <= 0.6" @click="changeZoom(-0.1)">
          <template #icon><SvgIcon icon="mdi:magnify-minus-outline" /></template>
        </NButton>
        <NButton size="tiny" quaternary :disabled="zoom >= 2" @click="changeZoom(0.1)">
          <template #icon><SvgIcon icon="mdi:magnify-plus-outline" /></template>
        </NButton>
        <NButton size="tiny" quaternary @click="zoom = 1">适应宽度</NButton>
      </div>
    </header>

    <div ref="viewer" class="pdf-stage">
      <div v-if="loading" class="pdf-state">
        <NSpin size="small" />
        <span>正在加载 PDF</span>
      </div>
      <div v-else-if="errorMessage" class="pdf-state pdf-state--error">
        <SvgIcon icon="mdi:file-alert-outline" />
        <span>{{ errorMessage }}</span>
      </div>
      <canvas v-show="!loading && !errorMessage" ref="canvas" class="pdf-canvas" />
    </div>
  </div>
</template>

<style scoped>
.pdf-viewer {
  display: flex;
  min-height: 0;
  flex: 1;
  flex-direction: column;
  overflow: hidden;
  border: 1px solid var(--th-line);
  border-radius: 10px;
  background: var(--th-sunken);
}

.pdf-toolbar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 7px 10px;
  border-bottom: 1px solid var(--th-line);
  background: var(--th-panel);
}

.pdf-toolbar__group {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
}

.pdf-page-control {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  color: var(--th-muted);
  font-size: 11px;
}

.pdf-page-control :deep(.n-input-number) {
  width: 62px;
}

.pdf-zoom-label {
  min-width: 38px;
  color: var(--th-muted);
  font-size: 11px;
  text-align: center;
}

.pdf-stage {
  --pdf-canvas-bg: #fff;

  display: flex;
  min-height: 0;
  flex: 1;
  align-items: flex-start;
  justify-content: center;
  overflow: auto;
  padding: 16px;
}

.pdf-canvas {
  display: block;
  max-width: none;
  flex: 0 0 auto;
  border-radius: 3px;
  background: var(--pdf-canvas-bg);
  box-shadow: 0 8px 28px rgb(15 23 42 / 12%);
}

.pdf-state {
  display: flex;
  min-height: 240px;
  align-items: center;
  justify-content: center;
  gap: 9px;
  color: var(--th-muted);
  font-size: 12px;
}

.pdf-state--error {
  color: var(--th-warn);
}
</style>
