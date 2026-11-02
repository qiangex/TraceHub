<script setup lang="ts">
import { onMounted, ref, watch } from 'vue';
import {
  createLibraryLink,
  deleteLibraryLink,
  fetchItemLibraryLinks,
  fetchLibraryDocuments,
  fetchLibraryVersions
} from '@/service/api';
import {
  LIBRARY_RELATION_OPTIONS,
  formatLocator,
  libraryRelationLabel
} from '@/constants/library';

defineOptions({ name: 'ItemLibraryPanel' });

const props = defineProps<{
  itemId: number;
  canManage: boolean;
}>();

const emit = defineEmits<{ changed: [] }>();

const links = ref<Api.Library.Link[]>([]);
const loading = ref(false);
const linkVisible = ref(false);
const searching = ref(false);
const linking = ref(false);
const keyword = ref('');
const documents = ref<Api.Library.Document[]>([]);
const selectedDocumentId = ref<number | null>(null);
const versions = ref<Api.Library.Version[]>([]);
const selectedVersionId = ref<number | null>(null);
const relationType = ref<Api.Library.RelationType>('evidence');
const note = ref('');
const previewVisible = ref(false);
const previewDocumentId = ref<number | null>(null);
const previewVersionId = ref<number | null>(null);

async function loadLinks() {
  loading.value = true;
  try {
    const { data } = await fetchItemLibraryLinks(props.itemId);
    links.value = data ?? [];
  } finally {
    loading.value = false;
  }
}

async function searchDocuments() {
  searching.value = true;
  try {
    const { data } = await fetchLibraryDocuments({
      keyword: keyword.value.trim() || undefined,
      page: 1,
      pageSize: 20
    });
    documents.value = data?.items ?? [];
  } finally {
    searching.value = false;
  }
}

async function openLinkDialog() {
  linkVisible.value = true;
  selectedDocumentId.value = null;
  versions.value = [];
  selectedVersionId.value = null;
  relationType.value = 'evidence';
  note.value = '';
  await searchDocuments();
}

async function selectDocument(documentId: number) {
  selectedDocumentId.value = documentId;
  selectedVersionId.value = null;
  versions.value = [];
  const { data } = await fetchLibraryVersions(documentId);
  versions.value = (data ?? []).filter(version => version.status === 'ready');
  selectedVersionId.value =
    versions.value.find(version => version.id === documents.value.find(item => item.id === documentId)?.current_version_id)
      ?.id ??
    versions.value[0]?.id ??
    null;
}

async function submitLink() {
  if (!selectedDocumentId.value || !selectedVersionId.value || linking.value) {
    window.$message?.warning('请选择资料和具体版本');
    return;
  }

  linking.value = true;
  try {
    const { error } = await createLibraryLink(selectedDocumentId.value, {
      item_id: props.itemId,
      version_id: selectedVersionId.value,
      relation_type: relationType.value,
      note: note.value.trim() || null
    });
    if (error) return;

    window.$message?.success('资料已关联');
    linkVisible.value = false;
    await loadLinks();
    emit('changed');
  } finally {
    linking.value = false;
  }
}

function unlink(link: Api.Library.Link) {
  window.$dialog?.warning({
    title: '解除资料关联',
    content: `确认解除「${link.document?.title ?? '这份资料'}」与当前记录的关联？资料本身不会被删除。`,
    positiveText: '解除关联',
    negativeText: '取消',
    onPositiveClick: async () => {
      const { error } = await deleteLibraryLink(link.id);
      if (error) return;
      window.$message?.success('已解除关联');
      await loadLinks();
      emit('changed');
    }
  });
}

function preview(link: Api.Library.Link) {
  previewDocumentId.value = link.document_id;
  previewVersionId.value = link.version_id;
  previewVisible.value = true;
}

watch(
  () => props.itemId,
  () => void loadLinks()
);

onMounted(loadLinks);
</script>

<template>
  <section class="record-panel__section item-library-panel">
    <div class="item-library-head">
      <div class="item-library-head__identity">
        <span class="item-library-head__icon">
          <SvgIcon icon="mdi:bookshelf" />
        </span>
        <div>
          <div class="flex items-baseline gap-7px">
            <h3>依据资料</h3>
            <span>{{ links.length }} 份</span>
          </div>
          <p>固定引用资料版本，便于回溯原文。</p>
        </div>
      </div>
      <NButton v-if="canManage" size="tiny" type="primary" secondary @click="openLinkDialog">
        <template #icon><SvgIcon icon="mdi:link-plus" /></template>
        关联
      </NButton>
    </div>

    <div v-if="loading" class="item-library-loading"><NSpin :size="16" /></div>
    <div v-else-if="!links.length" class="item-library-empty">
      <SvgIcon icon="mdi:file-link-outline" />
      <span>还没有关联依据资料</span>
    </div>
    <ul v-else class="item-library-list">
      <li v-for="link in links" :key="link.id">
        <button type="button" class="item-library-main" @click="preview(link)">
          <span class="item-library-title">{{ link.document?.title ?? '已删除资料' }}</span>
          <span class="item-library-meta">
            V{{ link.version?.version_no ?? '?' }} · {{ libraryRelationLabel(link.relation_type) }}
            <template v-if="formatLocator(link.locator)"> · {{ formatLocator(link.locator) }}</template>
          </span>
          <span v-if="link.quote" class="item-library-quote">{{ link.quote }}</span>
          <span v-if="link.note" class="item-library-note">{{ link.note }}</span>
        </button>
        <NButton
          v-if="canManage"
          size="tiny"
          quaternary
          type="error"
          title="解除关联"
          @click="unlink(link)"
        >
          解除
        </NButton>
      </li>
    </ul>

    <NModal
      v-model:show="linkVisible"
      preset="card"
      title="关联依据资料"
      :style="{ width: 'min(720px, calc(100vw - 32px))', maxHeight: 'calc(100vh - 32px)' }"
      content-scrollable
    >
      <div class="grid gap-14px">
        <div class="flex flex-wrap gap-8px">
          <NInput
            v-model:value="keyword"
            class="min-w-220px flex-1"
            clearable
            placeholder="搜索资料标题或文件名"
            @keyup.enter="searchDocuments"
          >
            <template #prefix><SvgIcon icon="mdi:magnify" /></template>
          </NInput>
          <NButton :loading="searching" @click="searchDocuments">搜索</NButton>
        </div>

        <div class="grid min-h-220px gap-12px sm:grid-cols-[minmax(0,1.15fr)_minmax(220px,0.85fr)]">
          <div class="overflow-hidden rd-9px border border-line">
            <div class="border-b border-line bg-sunken px-10px py-8px text-11px text-muted">
              {{ searching ? '正在搜索' : `${documents.length} 份资料` }}
            </div>
            <div class="max-h-300px overflow-y-auto p-6px">
              <button
                v-for="document in documents"
                :key="document.id"
                type="button"
                class="document-choice"
                :class="{ 'document-choice--active': selectedDocumentId === document.id }"
                @click="selectDocument(document.id)"
              >
                <strong>{{ document.title }}</strong>
                <span>{{ document.project?.name ?? '未归类项目' }} · {{ document.version_count }} 个版本</span>
              </button>
              <div v-if="!documents.length && !searching" class="px-10px py-28px text-center text-11px text-muted">
                没有匹配资料
              </div>
            </div>
          </div>

          <div class="flex flex-col gap-12px">
            <div>
              <label class="field-label">关联版本</label>
              <NSelect
                v-model:value="selectedVersionId"
                :options="versions.map(version => ({ label: `V${version.version_no} · ${version.original_filename}`, value: version.id }))"
                :disabled="!selectedDocumentId"
                placeholder="先选择资料"
              />
            </div>
            <div>
              <label class="field-label">关系类型</label>
              <NSelect v-model:value="relationType" :options="LIBRARY_RELATION_OPTIONS" />
            </div>
            <div>
              <label class="field-label">说明</label>
              <NInput
                v-model:value="note"
                type="textarea"
                :autosize="{ minRows: 3, maxRows: 6 }"
                maxlength="2000"
                placeholder="例如：需求范围以第 3 章为准"
              />
            </div>
          </div>
        </div>
      </div>

      <template #footer>
        <div class="flex justify-end gap-8px">
          <NButton :disabled="linking" @click="linkVisible = false">取消</NButton>
          <NButton
            type="primary"
            :loading="linking"
            :disabled="!selectedDocumentId || !selectedVersionId"
            @click="submitLink"
          >
            建立关联
          </NButton>
        </div>
      </template>
    </NModal>

    <LibraryPreviewDialog
      v-model:visible="previewVisible"
      :document-id="previewDocumentId"
      :version-id="previewVersionId"
    />
  </section>
</template>

<style scoped>
.item-library-panel {
  display: flex;
  flex-direction: column;
  overflow: hidden;
}

.item-library-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 10px;
  padding: 11px 16px 10px;
  border-bottom: 1px solid var(--th-line);
  background: var(--th-panel);
}

.item-library-head__identity {
  display: flex;
  min-width: 0;
  align-items: center;
  gap: 9px;
}

.item-library-head__icon {
  display: grid;
  width: 28px;
  height: 28px;
  flex: 0 0 auto;
  place-items: center;
  border: 1px solid color-mix(in srgb, rgb(var(--primary-color)) 14%, transparent);
  border-radius: 8px;
  background: rgb(var(--primary-color) / 0.08);
  color: rgb(var(--primary-color));
  font-size: 15px;
}

.item-library-head h3 {
  margin: 0;
  color: var(--th-ink);
  font-size: 14px;
  font-weight: 650;
}

.item-library-head span {
  color: var(--th-muted);
  font-size: 10px;
}

.item-library-head p {
  margin: 2px 0 0;
  color: var(--th-muted);
  font-size: 10px;
}

.item-library-empty {
  display: flex;
  align-items: center;
  gap: 7px;
  margin: 10px 12px 12px;
  padding: 11px;
  border: 1px dashed var(--th-line-strong);
  border-radius: 8px;
  color: var(--th-muted);
  font-size: 11px;
}

.item-library-loading {
  display: grid;
  padding: 20px;
  place-items: center;
}

.item-library-list {
  display: flex;
  max-height: 260px;
  flex-direction: column;
  gap: 7px;
  margin: 0;
  overflow-y: auto;
  padding: 10px 12px 12px;
  list-style: none;
}

.item-library-list li {
  display: flex;
  min-width: 0;
  align-items: flex-start;
  gap: 6px;
  padding: 9px;
  border: 1px solid var(--th-line);
  border-radius: 8px;
  background: var(--th-panel);
}

.item-library-main {
  display: flex;
  min-width: 0;
  flex: 1;
  cursor: pointer;
  flex-direction: column;
  align-items: flex-start;
  gap: 3px;
  border: 0;
  background: transparent;
  text-align: left;
}

.item-library-title {
  overflow: hidden;
  max-width: 100%;
  color: var(--th-ink);
  font-size: 11.5px;
  font-weight: 600;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.item-library-main:hover .item-library-title {
  color: rgb(var(--primary-color));
}

.item-library-meta,
.item-library-note {
  color: var(--th-muted);
  font-size: 10px;
}

.item-library-quote {
  display: -webkit-box;
  overflow: hidden;
  color: var(--th-ink-soft);
  font-size: 10.5px;
  line-height: 1.5;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
}

.document-choice {
  display: flex;
  width: 100%;
  min-width: 0;
  cursor: pointer;
  flex-direction: column;
  align-items: flex-start;
  gap: 3px;
  padding: 9px 10px;
  border: 1px solid transparent;
  border-radius: 7px;
  background: transparent;
  text-align: left;
}

.document-choice:hover,
.document-choice--active {
  border-color: color-mix(in srgb, rgb(var(--primary-color)) 20%, var(--th-line));
  background: var(--th-primary-soft, var(--th-sunken));
}

.document-choice strong {
  overflow: hidden;
  width: 100%;
  color: var(--th-ink);
  font-size: 11.5px;
  font-weight: 600;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.document-choice span {
  color: var(--th-muted);
  font-size: 10px;
}
</style>
