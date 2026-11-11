<script setup lang="ts">
import { computed, nextTick, ref, watch } from 'vue';
import { fetchLibraryPreview, fetchLibraryPreviewFile, downloadLibraryVersion } from '@/service/api';
import PdfDocumentPreview from './pdf-document-preview.vue';

defineOptions({ name: 'LibraryPreviewDialog' });

const props = withDefaults(
  defineProps<{
    documentId: number | null;
    versionId?: number | null;
    locator?: Record<string, unknown> | null;
  }>(),
  {
    versionId: null,
    locator: null
  }
);

const visible = defineModel<boolean>('visible', { required: true });
const loading = ref(false);
const preview = ref<Api.Library.Preview | null>(null);
const pdfBlob = ref<Blob | null>(null);
const activeSheet = ref('');
const textBody = ref<HTMLElement | null>(null);
const textLocatorMissing = ref(false);

const currentSheet = computed(
  () => preview.value?.sheets.find(sheet => sheet.name === activeSheet.value) ?? preview.value?.sheets[0] ?? null
);
const sheetColumnCount = computed(() =>
  Math.max(1, ...(currentSheet.value?.rows.map(row => row.length) ?? [1]))
);
const initialPdfPage = computed(() => Number(props.locator?.page ?? 1));
const sectionLocator = computed(() => {
  const section = props.locator?.section;
  return typeof section === 'string' && section.trim() ? section.trim() : '';
});
const rowLocator = computed(() => {
  const row = props.locator?.row_from ?? props.locator?.row;
  return typeof row === 'number' && row > 0 ? Math.floor(row) : null;
});

watch(
  () => [visible.value, props.documentId, props.versionId] as const,
  () => {
    if (visible.value && props.documentId) void load();
    if (!visible.value) clearPdf();
  },
  { immediate: true }
);

async function load() {
  if (!props.documentId) return;

  clearPdf();
  preview.value = null;
  loading.value = true;
  try {
    const { data, error } = await fetchLibraryPreview(props.documentId, props.versionId);
    if (error || !data) return;

    preview.value = data;
    activeSheet.value =
      typeof props.locator?.sheet === 'string' ? props.locator.sheet : data.sheets[0]?.name ?? '';
    textLocatorMissing.value = false;
    await nextTick();
    window.requestAnimationFrame(() => locateInText());
    if (data.kind === 'pdf' && props.versionId) {
      const file = await fetchLibraryPreviewFile(props.versionId);
      if (file.data) pdfBlob.value = file.data;
    }
  } finally {
    loading.value = false;
  }
}

function clearPdf() {
  pdfBlob.value = null;
  textBody.value
    ?.querySelectorAll('.library-preview__target')
    .forEach(element => element.classList.remove('library-preview__target'));
}

/** Markdown/纯文本没有页码，按命中章节或行号滚到对应位置。 */
function locateInText() {
  const root = textBody.value;
  if (!root) return;

  let target: HTMLElement | null = null;
  const section = sectionLocator.value;
  if (section) {
    const headings = Array.from(root.querySelectorAll<HTMLElement>('h1, h2, h3, h4, h5, h6'));
    target =
      headings.find(heading => normalizeText(heading.textContent) === normalizeText(section)) ??
      headings.find(heading => normalizeText(heading.textContent).includes(normalizeText(section))) ??
      null;
  }

  if (!target && rowLocator.value) {
    const rows = Array.from(root.querySelectorAll<HTMLElement>('tr'));
    target = rows[Math.max(0, rowLocator.value - 1)] ?? null;
  }

  if (target) {
    target.scrollIntoView({ block: 'center' });
    target.classList.add('library-preview__target');
    return;
  }

  if (section || rowLocator.value) textLocatorMissing.value = true;
}

function normalizeText(value: string | null | undefined) {
  return (value ?? '').replace(/\s+/g, '').toLowerCase();
}

function download() {
  if (!props.versionId) return;
  void downloadLibraryVersion(props.versionId);
}

</script>

<template>
  <NModal
    v-model:show="visible"
    preset="card"
    title="资料预览"
    :style="{ width: 'min(1180px, calc(100vw - 24px))', height: 'min(820px, calc(100dvh - 24px))' }"
    :content-style="{ minHeight: 0, overflow: 'hidden' }"
    @after-leave="clearPdf"
  >
    <div class="flex h-full min-h-0 flex-col">
      <header class="mb-10px flex shrink-0 flex-wrap items-center gap-8px text-11px text-muted">
        <span class="min-w-0 flex-1 truncate text-13px font-550 text-ink" :title="preview?.filename">
          {{ preview?.filename ?? '正在准备预览' }}
        </span>
        <NTag v-if="preview?.ocr_used" size="tiny" type="warning" :bordered="false">包含 OCR 文本</NTag>
        <span v-if="preview?.locator_support.length">
          定位：{{ preview.locator_support.join(' / ') }}
        </span>
        <NButton size="tiny" :disabled="!versionId" @click="download">
          <template #icon><SvgIcon icon="mdi:download-outline" /></template>
          下载原文件
        </NButton>
      </header>

      <NAlert v-if="preview?.warning" class="mb-10px shrink-0" type="warning" :bordered="false">
        {{ preview.warning }}
      </NAlert>
      <NAlert
        v-if="textLocatorMissing && (sectionLocator || rowLocator)"
        class="mb-10px shrink-0"
        type="info"
        :bordered="false"
      >
        未在原文中找到精确位置，已打开整篇资料。
      </NAlert>

      <div v-if="loading" class="grid min-h-0 flex-1 place-items-center rd-10px border border-line bg-sunken">
        <div class="flex flex-col items-center gap-10px">
          <NSpin size="small" />
          <span class="text-12px text-muted">正在加载预览</span>
        </div>
      </div>

      <PdfDocumentPreview
        v-else-if="preview?.kind === 'pdf' && pdfBlob"
        :blob="pdfBlob"
        :initial-page="initialPdfPage"
      />

      <div
        v-else-if="preview?.kind === 'markdown'"
        ref="textBody"
        class="min-h-0 flex-1 overflow-y-auto rd-10px border border-line bg-panel px-24px py-20px"
      >
        <MarkdownBlock :source="preview.text ?? ''" />
      </div>

      <pre
        v-else-if="preview?.kind === 'text'"
        ref="textBody"
        class="m-0 min-h-0 flex-1 overflow-auto whitespace-pre-wrap break-words rd-10px border border-line bg-panel p-20px text-12px leading-relaxed text-ink-soft"
      >{{ preview.text }}</pre>

      <div v-else-if="preview?.kind === 'sheet'" class="flex min-h-0 flex-1 flex-col overflow-hidden">
        <NTabs v-model:value="activeSheet" type="line" size="small" class="shrink-0">
          <NTab v-for="sheet in preview.sheets" :key="sheet.name" :name="sheet.name" :tab="sheet.name" />
        </NTabs>
        <div class="min-h-0 flex-1 overflow-auto rd-b-10px border border-t-0 border-line bg-panel">
          <table v-if="currentSheet" class="min-w-full border-collapse text-11px">
            <tbody>
              <tr v-for="(row, rowIndex) in currentSheet.rows" :key="rowIndex">
                <th class="sticky left-0 z-1 border border-line bg-sunken px-8px py-5px text-right font-500 tabular-nums text-muted">
                  {{ rowIndex + 1 }}
                </th>
                <td
                  v-for="columnIndex in sheetColumnCount"
                  :key="columnIndex"
                  class="max-w-320px min-w-110px border border-line px-9px py-5px align-top text-ink-soft"
                >
                  {{ row[columnIndex - 1] ?? '' }}
                </td>
              </tr>
            </tbody>
          </table>
          <p v-if="currentSheet?.truncated" class="m-0 border-t border-line bg-warn-soft px-12px py-8px text-11px text-warn">
            大表只展示前 {{ currentSheet.rows.length }} 行，完整内容请下载原文件。
          </p>
        </div>
      </div>

      <div
        v-else-if="!loading"
        class="grid min-h-0 flex-1 place-items-center rd-10px border border-dashed border-line bg-sunken px-20px text-center"
      >
        <div class="flex flex-col items-center gap-8px">
          <SvgIcon icon="mdi:file-eye-outline" class="text-30px text-muted" />
          <p class="m-0 text-13px font-550 text-ink">暂时无法在线预览</p>
          <span class="max-w-420px text-11px leading-relaxed text-muted">
            可以下载原文件查看；如果这份资料刚上传，转换和 OCR 完成后再试一次。
          </span>
        </div>
      </div>
    </div>
  </NModal>
</template>

<style scoped>
:deep(.library-preview__target) {
  border-radius: 4px;
  outline: 2px solid color-mix(in srgb, rgb(var(--primary-color)) 38%, transparent);
  outline-offset: 3px;
  background: color-mix(in srgb, rgb(var(--primary-color)) 7%, transparent);
}
</style>
