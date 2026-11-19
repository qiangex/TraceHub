<script setup lang="ts">
import { ref } from 'vue';
import { formatLocator, libraryRelationLabel } from '@/constants/library';
import { downloadAttachment } from '@/service/api';
import { downloadBlob, formatDateTime } from '@/utils/common';
import { isPreviewableAttachment } from '@/utils/preview';

defineOptions({
  name: 'ItemDrawerLibraryPane'
});

defineProps<{
  item: Api.Item.Detail;
  libraryLinks: Api.Library.Link[];
}>();

const previewTarget = ref<Api.Attachment.ListItem | null>(null);
const previewVisible = ref(false);
const documentPreviewVisible = ref(false);
const documentPreviewId = ref<number | null>(null);
const documentPreviewVersionId = ref<number | null>(null);
const documentPreviewLocator = ref<Record<string, unknown> | null>(null);

function sizeInKb(size: number) {
  return `${Math.max(1, Math.round(size / 1024))} KB`;
}

async function downloadFile(file: Api.Attachment.ListItem) {
  const { blob, filename } = await downloadAttachment(file.id);

  if (blob) {
    downloadBlob(blob, filename ?? file.filename);
  }
}

function openFile(file: Api.Attachment.ListItem) {
  if (!isPreviewableAttachment(file.content_type)) {
    void downloadFile(file);
    return;
  }

  previewTarget.value = file;
  previewVisible.value = true;
}

function openDocument(link: Api.Library.Link) {
  documentPreviewId.value = link.document_id;
  documentPreviewVersionId.value = link.version_id;
  documentPreviewLocator.value = link.locator ?? null;
  documentPreviewVisible.value = true;
}
</script>

<template>
  <section
    id="item-drawer-pane-library"
    class="item-drawer__pane [--library-link-accent:#0e9384] dark:[--library-link-accent:#4fd1c5]"
    role="tabpanel"
    aria-labelledby="item-drawer-tab-library"
  >
    <section v-if="libraryLinks.length" class="item-drawer__section">
      <div class="item-drawer__section-head">
        <h3>关联资料</h3>
        <span>{{ libraryLinks.length }} 份</span>
      </div>
      <ul class="item-drawer__links">
        <li v-for="link in libraryLinks" :key="link.id">
          <span class="item-drawer__link-icon">
            <SvgIcon icon="mdi:file-document-outline" />
          </span>
          <div class="item-drawer__link-body">
            <button
              type="button"
              class="item-drawer__link-title item-drawer__link-title--button"
              :title="`预览 ${link.document?.title ?? '未命名资料'}`"
              @click="openDocument(link)"
            >
              {{ link.document?.title ?? '未命名资料' }}
            </button>
            <p class="item-drawer__link-meta">
              {{ link.document?.project?.name ?? '未归类项目' }}
              · V{{ link.version?.version_no ?? '?' }}
              · {{ libraryRelationLabel(link.relation_type) }}
              <template v-if="formatLocator(link.locator)"> · {{ formatLocator(link.locator) }}</template>
            </p>
            <p v-if="link.note" class="item-drawer__link-note">{{ link.note }}</p>
            <blockquote v-if="link.quote" class="item-drawer__link-quote">{{ link.quote }}</blockquote>
          </div>
          <NButton size="tiny" quaternary :title="`预览 ${link.document?.title ?? '资料'}`" @click="openDocument(link)">
            <template #icon><SvgIcon icon="mdi:eye-outline" /></template>
          </NButton>
        </li>
      </ul>
    </section>

    <section v-if="item.attachments.length" class="item-drawer__section">
      <div class="item-drawer__section-head">
        <h3>附件</h3>
        <span>{{ item.attachments.length }} 个</span>
      </div>
      <ul class="item-drawer__attachments">
        <li v-for="file in item.attachments" :key="file.id">
          <span class="item-drawer__attachment-icon">
            <SvgIcon icon="mdi:paperclip" />
          </span>
          <div class="item-drawer__attachment-body">
            <button type="button" class="item-drawer__attachment-download" @click="openFile(file)">
              {{ file.filename }}
            </button>
            <p>
              {{ sizeInKb(file.size) }}
              <template v-if="file.uploader"> · {{ file.uploader.display_name }}</template>
              · {{ formatDateTime(file.created_at) }}
            </p>
          </div>
          <NButton
            v-if="isPreviewableAttachment(file.content_type)"
            size="tiny"
            quaternary
            :title="`下载 ${file.filename}`"
            @click="downloadFile(file)"
          >
            <template #icon><SvgIcon icon="mdi:download-outline" /></template>
          </NButton>
        </li>
      </ul>
    </section>

    <div v-if="!libraryLinks.length && !item.attachments.length" class="item-drawer__empty-state">
      <SvgIcon icon="mdi:bookshelf" />
      <span>暂无关联资料或附件</span>
    </div>

    <AttachmentPreviewDialog v-model:visible="previewVisible" :attachment="previewTarget" />
    <LibraryPreviewDialog
      v-model:visible="documentPreviewVisible"
      :document-id="documentPreviewId"
      :version-id="documentPreviewVersionId"
      :locator="documentPreviewLocator"
    />
  </section>
</template>

<style scoped>
.item-drawer__links,
.item-drawer__attachments {
  margin: 0;
  overflow: hidden;
  border: 1px solid var(--th-line);
  border-radius: 10px;
  padding: 0;
  list-style: none;
}

.item-drawer__links li,
.item-drawer__attachments li {
  min-width: 0;
  padding: 10px 12px;
}

.item-drawer__links li + li,
.item-drawer__attachments li + li {
  border-top: 1px solid var(--th-line);
}

.item-drawer__links li,
.item-drawer__attachments li {
  display: flex;
  align-items: flex-start;
  gap: 9px;
}

.item-drawer__link-icon,
.item-drawer__attachment-icon {
  display: grid;
  width: 30px;
  height: 32px;
  flex: 0 0 30px;
  place-items: center;
  border-radius: 8px;
  background: color-mix(in srgb, var(--library-link-accent) 9%, var(--th-panel));
  color: var(--library-link-accent);
  font-size: 15px;
}

.item-drawer__attachment-icon {
  background: color-mix(in srgb, var(--th-muted) 8%, var(--th-panel));
  color: var(--th-muted);
}

.item-drawer__link-body,
.item-drawer__attachment-body {
  min-width: 0;
  flex: 1;
}

.item-drawer__link-title {
  display: block;
  width: 100%;
  border: 0;
  padding: 0;
  background: transparent;
  text-align: left;
  color: var(--th-ink);
  font-size: 12.5px;
  font-weight: 600;
  line-height: 1.5;
  overflow-wrap: anywhere;
}

.item-drawer__link-title--button {
  cursor: pointer;
}

.item-drawer__link-title--button:hover {
  color: rgb(var(--primary-color));
  text-decoration: underline;
}

.item-drawer__link-meta,
.item-drawer__link-note {
  margin: 3px 0 0;
  color: var(--th-muted);
  font-size: 10.5px;
  line-height: 1.6;
  overflow-wrap: anywhere;
}

.item-drawer__link-note {
  color: var(--th-ink-soft);
  font-size: 11.5px;
}

.item-drawer__link-quote {
  margin: 6px 0 0;
  border-left: 2px solid color-mix(in srgb, var(--library-link-accent) 40%, var(--th-line));
  border-radius: 0 6px 6px 0;
  padding: 6px 9px;
  background: var(--th-sunken);
  color: var(--th-ink-soft);
  font-size: 11.5px;
  line-height: 1.6;
  overflow-wrap: anywhere;
  white-space: pre-wrap;
}

.item-drawer__attachment-download {
  display: block;
  overflow: hidden;
  width: 100%;
  border: 0;
  padding: 0;
  background: transparent;
  color: var(--th-ink-soft);
  font-size: 12.5px;
  line-height: 1.5;
  text-align: left;
  text-overflow: ellipsis;
  white-space: nowrap;
  cursor: pointer;
}

.item-drawer__attachment-download:hover {
  color: rgb(var(--primary-color));
  text-decoration: underline;
}

.item-drawer__attachment-body p {
  margin: 3px 0 0;
  color: var(--th-muted);
  font-size: 10.5px;
  font-variant-numeric: tabular-nums;
  line-height: 1.5;
}
</style>
