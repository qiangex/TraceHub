<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import { useLoading } from '@sa/hooks';
import { LIBRARY_WRITE_MENU_KEYS } from '@/constants/menu-access';
import { fetchLibraryDocumentDetail, fetchLibraryDocumentLinks } from '@/service/api';
import { libraryCategoryColor, libraryCategoryLabel } from '@/constants/library';
import { useMetaStore } from '@/store/modules/meta';
import { useAuth } from '@/hooks/business/use-auth';
import { formatDateTime } from '@/utils/common';
import {
  PERM_IMPORT_ADD,
  PERM_LIBRARY_EDIT,
  PERM_LIBRARY_REMOVE,
  PERM_LIBRARY_UPLOAD
} from '@/constants/permissions';
import LibraryDocumentEditDialog from './components/library-document-edit-dialog.vue';
import LibraryDocumentSidebar from './components/library-document-sidebar.vue';
import LibraryDocumentVersionPanel from './components/library-document-version-panel.vue';
import LibraryDocumentMergeDialog from './components/library-document-merge-dialog.vue';
import { EVENT_LABELS } from './modules/document-labels';
import { useDocumentActions } from './modules/use-document-actions';

const route = useRoute();
const router = useRouter();
const metaStore = useMetaStore();
const { hasAuth, hasMenuAccess } = useAuth();
const { loading, startLoading, endLoading } = useLoading();

const documentDetail = ref<Api.Library.Detail | null>(null);
const loadError = ref<'not-found' | 'error' | null>(null);
const links = ref<Api.Library.Link[]>([]);
const itemDrawerVisible = ref(false);
const itemDrawerItemId = ref<number | null>(null);
let requestSequence = 0;

const documentId = computed(() => Number(route.params.id));
const canManageDocument = computed(() => hasMenuAccess(LIBRARY_WRITE_MENU_KEYS));
const canEditDocument = computed(() => canManageDocument.value && hasAuth(PERM_LIBRARY_EDIT));
const canRemoveDocument = computed(() => canManageDocument.value && hasAuth(PERM_LIBRARY_REMOVE));
const canUploadVersion = computed(() => canManageDocument.value && hasAuth(PERM_LIBRARY_UPLOAD));
const canImportToLedger = computed(() => canManageDocument.value && hasAuth(PERM_IMPORT_ADD));
const pageStyle = computed<Record<string, string>>(() =>
  documentDetail.value
    ? { '--library-accent': libraryCategoryColor(documentDetail.value.category) }
    : { '--library-accent': 'var(--th-primary)' }
);

const {
  previewVisible,
  previewVersionId,
  editVisible,
  mergeVisible,
  uploadVisible,
  actionPending,
  creatingImport,
  heroMoreOptions,
  versionMoreOptions,
  preview,
  download,
  openUpload,
  openEdit,
  requestRestore,
  importToLedger,
  handleHeroMore,
  handleMerged,
  handleVersionMore
} = useDocumentActions({
  documentId,
  documentDetail,
  canEditDocument,
  canRemoveDocument,
  canUploadVersion,
  canImportToLedger,
  reload: load
});

async function load() {
  const sequence = ++requestSequence;
  loadError.value = null;

  if (!Number.isInteger(documentId.value) || documentId.value <= 0) {
    documentDetail.value = null;
    loadError.value = 'not-found';
    return;
  }

  startLoading();
  try {
    const [documentRes, linksRes] = await Promise.all([
      fetchLibraryDocumentDetail(documentId.value, true),
      fetchLibraryDocumentLinks(documentId.value, true)
    ]);
    if (sequence !== requestSequence) return;

    if (documentRes.error) {
      documentDetail.value = null;
      links.value = [];
      loadError.value = documentRes.response?.status === 404 ? 'not-found' : 'error';
      return;
    }

    documentDetail.value = documentRes.data ?? null;
    links.value = linksRes.data ?? [];
    if (!documentDetail.value) loadError.value = 'not-found';
    const requestedVersion = Number(route.query.version);
    if (requestedVersion > 0) {
      previewVersionId.value = requestedVersion;
      previewVisible.value = true;
    }
  } finally {
    if (sequence === requestSequence) endLoading();
  }
}

function backToList() {
  router.push({ name: 'library_documents' });
}

function openItem(item?: Api.Library.LinkedItem | null) {
  if (!item) return;

  itemDrawerItemId.value = item.id;
  itemDrawerVisible.value = true;
}

function scrollToLinks() {
  if (route.hash !== '#library-links' || !documentDetail.value) return;

  window.setTimeout(() => {
    document.getElementById('library-links')?.scrollIntoView({ behavior: 'smooth', block: 'start' });
  }, 320);
}

watch(documentId, () => {
  documentDetail.value = null;
  links.value = [];
  loadError.value = null;
  if (documentId.value) void load();
});

onMounted(async () => {
  await metaStore.load();
  await load();
  scrollToLinks();
});

watch(() => route.hash, scrollToLinks);
</script>

<template>
  <NSpin class="library-detail-spin" content-class="library-detail-spin__content" :show="loading">
    <PageError
      v-if="loadError"
      :title="loadError === 'not-found' ? '资料不存在或已删除' : '资料加载失败'"
      :message="
        loadError === 'not-found'
          ? '这份资料可能已被移入回收站，或链接中的编号有误。'
          : '请检查网络连接或后端服务后重试。'
      "
      :retry-text="loadError === 'not-found' ? '重新加载' : '重试'"
      :tone="loadError === 'not-found' ? 'warning' : 'danger'"
      @retry="load"
    >
      <NButton size="small" @click="backToList">返回资料库</NButton>
    </PageError>

    <div v-else-if="documentDetail" class="library-detail-page" :style="pageStyle">
      <header class="card library-hero">
        <div class="library-hero__identity">
          <div class="library-eyebrow">
            <span class="library-category">
              <i />
              {{ libraryCategoryLabel(documentDetail.category) }}
            </span>
            <NTag v-if="documentDetail.status === 'recycling'" size="small" type="warning" :bordered="false">
              回收站
            </NTag>
            <span class="text-11px text-muted">{{ documentDetail.version_count }} 个版本</span>
            <span class="text-11px text-muted">{{ documentDetail.link_count }} 条台账依据</span>
          </div>
          <h1>{{ documentDetail.title }}</h1>
          <p v-if="documentDetail.description" class="library-description">{{ documentDetail.description }}</p>
          <div class="library-meta">
            <span><SvgIcon icon="mdi:folder-outline" />{{ documentDetail.project?.name ?? '未归类项目' }}</span>
            <span><SvgIcon icon="mdi:account-outline" />{{ documentDetail.uploader?.display_name ?? '未知上传人' }}</span>
            <span><SvgIcon icon="mdi:clock-outline" />{{ formatDateTime(documentDetail.updated_at) }} 更新</span>
          </div>
        </div>

        <div
          v-if="canEditDocument || canRemoveDocument || canUploadVersion"
          class="library-hero__actions"
        >
          <NButton v-if="canEditDocument" size="small" secondary @click="openEdit">
            <template #icon><SvgIcon icon="mdi:pencil-outline" /></template>
            编辑信息
          </NButton>
          <NButton
            v-if="documentDetail.status === 'active' && canUploadVersion"
            size="small"
            type="primary"
            @click="openUpload"
          >
            <template #icon><SvgIcon icon="mdi:upload-outline" /></template>
            上传新版本
          </NButton>
          <NButton
            v-else-if="documentDetail.status !== 'active' && canEditDocument"
            size="small"
            type="primary"
            secondary
            @click="requestRestore"
          >
            恢复资料
          </NButton>
          <NDropdown
            v-if="heroMoreOptions.length"
            trigger="click"
            :options="heroMoreOptions"
            @select="handleHeroMore"
          >
            <NButton size="small" secondary>
              <template #icon><SvgIcon icon="mdi:dots-horizontal" /></template>
              更多
            </NButton>
          </NDropdown>
        </div>
      </header>

      <div class="library-layout">
        <main class="library-main">
          <LibraryDocumentVersionPanel
            :versions="documentDetail.versions"
            :current-version-id="documentDetail.current_version_id"
            :can-edit-document="canEditDocument"
            :can-import-to-ledger="canImportToLedger"
            :action-pending="actionPending"
            :more-options="versionMoreOptions"
            @preview="preview"
            @download="download"
            @version-more="handleVersionMore"
          />

          <section class="card library-section">
            <div class="library-section__head">
              <h2>资料动态</h2>
              <span class="text-11px text-muted">{{ documentDetail.events.length }} 条记录</span>
            </div>

            <div v-if="!documentDetail.events.length" class="library-empty">还没有资料动态。</div>
            <ol v-else class="event-list">
              <li v-for="event in documentDetail.events" :key="event.id">
                <span class="event-dot" />
                <div>
                  <strong>{{ EVENT_LABELS[event.kind] ?? event.kind }}</strong>
                  <p>{{ event.message }}</p>
                  <small>
                    {{ event.actor?.display_name ?? '系统' }} · {{ formatDateTime(event.created_at) }}
                  </small>
                </div>
              </li>
            </ol>
          </section>
        </main>

        <LibraryDocumentSidebar
          :current-version="documentDetail.current_version"
          :links="links"
          :can-import-to-ledger="canImportToLedger"
          :creating-import="creatingImport"
          @preview="preview"
          @download="download"
          @import-version="importToLedger"
          @open-item="openItem"
        />
      </div>

      <LibraryUploadDialog
        v-if="canUploadVersion"
        v-model:visible="uploadVisible"
        :target-document-id="documentDetail.id"
        :default-project-id="documentDetail.project_id"
        :default-category="documentDetail.category"
        @uploaded="load"
      />
      <LibraryPreviewDialog
        v-model:visible="previewVisible"
        :document-id="documentDetail.id"
        :version-id="previewVersionId"
      />
      <LibraryDocumentEditDialog
        v-model:visible="editVisible"
        :document="documentDetail"
        @saved="load"
      />
      <LibraryDocumentMergeDialog
        v-model:visible="mergeVisible"
        :document="documentDetail"
        @merged="handleMerged"
      />
      <ItemDrawer v-model:visible="itemDrawerVisible" :item-id="itemDrawerItemId" />
    </div>
  </NSpin>
</template>

<style src="@/styles/pages/library/document.css"></style>
