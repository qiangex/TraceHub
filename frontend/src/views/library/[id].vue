<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import type { DropdownOption } from 'naive-ui';
import { useBoolean, useLoading } from '@sa/hooks';
import { LIBRARY_WRITE_MENU_KEYS } from '@/constants/menu-access';
import {
  createImportTasks,
  downloadLibraryVersion,
  fetchLibraryDocument,
  fetchLibraryDocumentLinks,
  fetchLibraryVersionCandidates,
  mergeLibraryDocument,
  recycleLibraryDocument,
  reprocessLibraryVersion,
  restoreLibraryDocument,
  setCurrentLibraryVersion,
  splitLibraryVersion,
  updateLibraryDocument
} from '@/service/api';
import {
  LIBRARY_CATEGORY_OPTIONS,
  formatFileSize,
  formatLocator,
  libraryCategoryColor,
  libraryCategoryLabel,
  libraryRelationLabel
} from '@/constants/library';
import { useMetaStore } from '@/store/modules/meta';
import { useAuth } from '@/hooks/business/auth';
import { formatDateTime } from '@/utils/common';

const route = useRoute();
const router = useRouter();
const metaStore = useMetaStore();
const { hasMenuAccess } = useAuth();
const { loading, startLoading, endLoading } = useLoading();
const { bool: uploadVisible, setTrue: openUpload } = useBoolean();

const document = ref<Api.Library.Detail | null>(null);
const loadError = ref<'not-found' | 'error' | null>(null);
const links = ref<Api.Library.Link[]>([]);
const previewVisible = ref(false);
const previewVersionId = ref<number | null>(null);
const editVisible = ref(false);
const mergeVisible = ref(false);
const mergeCandidates = ref<Api.Library.VersionCandidate[]>([]);
const detectingVersions = ref(false);
const mergingDocumentId = ref<number | null>(null);
const saving = ref(false);
const actionPending = ref<number | null>(null);
const creatingImport = ref(false);
let requestSequence = 0;

const documentId = computed(() => Number(route.params.id));
const canManage = computed(() => hasMenuAccess(LIBRARY_WRITE_MENU_KEYS));
const currentVersion = computed(() => document.value?.current_version ?? null);
const activeVersions = computed(() => document.value?.versions ?? []);
const heroMoreOptions = computed<DropdownOption[]>(() => {
  if (document.value?.status !== 'active') return [];

  return [
    { label: '版本归并', key: 'merge' },
    {
      label: '移入回收站',
      key: 'recycle',
      props: { style: { color: 'var(--th-danger)' } }
    }
  ];
});
const pageStyle = computed<Record<string, string>>(() =>
  document.value
    ? { '--library-accent': libraryCategoryColor(document.value.category) }
    : { '--library-accent': 'var(--th-primary)' }
);
const editForm = reactive({
  title: '',
  project_id: null as number | null,
  category: 'other',
  description: ''
});

const VERSION_STATUS_LABELS: Record<string, string> = {
  processing: '处理中',
  ready: '可用',
  failed: '处理失败'
};

const OCR_STATUS_LABELS: Record<string, string> = {
  pending: '等待识别',
  done: '已完成',
  failed: '识别失败',
  unavailable: '服务不可用',
  not_needed: '无需识别'
};

const INDEX_STATUS_LABELS: Record<string, string> = {
  pending: '等待索引',
  lexical: '关键词索引',
  semantic: '语义索引',
  failed: '索引失败'
};

const EVENT_LABELS: Record<string, string> = {
  version: '新增版本',
  auto_merge: '自动归并',
  update: '资料更新',
  delete: '移入回收站',
  restore: '恢复资料',
  set_current: '切换当前版本',
  split_in: '拆分生成',
  split_out: '拆出版本',
  merge_in: '并入资料',
  reprocess: '重新处理',
  import: '导入台账'
};

function versionStatusType(status: string): 'default' | 'info' | 'success' | 'error' {
  if (status === 'ready') return 'success';
  if (status === 'failed') return 'error';
  if (status === 'processing') return 'info';
  return 'default';
}

async function load() {
  const sequence = ++requestSequence;
  loadError.value = null;

  if (!Number.isInteger(documentId.value) || documentId.value <= 0) {
    document.value = null;
    loadError.value = 'not-found';
    return;
  }

  startLoading();
  try {
    const [documentRes, linksRes] = await Promise.all([
      fetchLibraryDocument(documentId.value, true),
      fetchLibraryDocumentLinks(documentId.value, true)
    ]);
    if (sequence !== requestSequence) return;

    if (documentRes.error) {
      document.value = null;
      links.value = [];
      loadError.value = documentRes.response?.status === 404 ? 'not-found' : 'error';
      return;
    }

    document.value = documentRes.data ?? null;
    links.value = linksRes.data ?? [];
    if (!document.value) loadError.value = 'not-found';
    if (document.value) {
      Object.assign(editForm, {
        title: document.value.title,
        project_id: document.value.project_id ?? null,
        category: document.value.category,
        description: document.value.description ?? ''
      });
    }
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
  router.push({ name: 'records_library' });
}

function scrollToLinks() {
  if (route.hash !== '#library-links' || !document.value) return;

  window.setTimeout(() => {
    window.document.getElementById('library-links')?.scrollIntoView({ behavior: 'smooth', block: 'start' });
  }, 320);
}

function preview(versionId?: number | null) {
  previewVersionId.value = versionId ?? currentVersion.value?.id ?? null;
  previewVisible.value = true;
}

function requestSetCurrent(version: Api.Library.Version) {
  if (version.id === currentVersion.value?.id || actionPending.value) return;

  window.$dialog?.warning({
    title: '切换当前版本',
    content: `确认将 V${version.version_no}「${version.original_filename}」设为当前版本？新检索和记录关联会默认使用这一版，已有记录仍固定引用原版本。`,
    positiveText: '设为当前',
    negativeText: '取消',
    onPositiveClick: async () => {
      actionPending.value = version.id;
      try {
        const { error } = await setCurrentLibraryVersion(documentId.value, version.id);
        if (error) return;
        window.$message?.success(`当前版本已切换为 V${version.version_no}`);
        await load();
      } finally {
        actionPending.value = null;
      }
    }
  });
}

function requestReprocess(version: Api.Library.Version) {
  window.$dialog?.warning({
    title: '重新处理版本',
    content: `将重新执行转换、OCR 和索引：V${version.version_no}。已有台账引用不会改变。`,
    positiveText: '重新处理',
    negativeText: '取消',
    onPositiveClick: async () => {
      actionPending.value = version.id;
      try {
        const { error } = await reprocessLibraryVersion(documentId.value, version.id);
        if (error) return;
        window.$message?.success('已加入后台处理队列');
        await load();
      } finally {
        actionPending.value = null;
      }
    }
  });
}

function requestSplit(version: Api.Library.Version) {
  window.$dialog?.warning({
    title: '拆分为独立资料',
    content: `确认将 V${version.version_no} 从「${document.value?.title ?? '当前资料'}」拆出，成为一份独立资料？已有台账引用会改指向拆出的版本。`,
    positiveText: '拆分版本',
    negativeText: '取消',
    positiveButtonProps: { type: 'error' },
    onPositiveClick: async () => {
      actionPending.value = version.id;
      try {
        const { data, error } = await splitLibraryVersion(documentId.value, version.id);
        if (error || !data) return;
        window.$message?.success('版本已拆分为独立资料');
        router.push({ name: 'library', params: { id: data.id } });
      } finally {
        actionPending.value = null;
      }
    }
  });
}

async function openVersionMerge() {
  if (!document.value || detectingVersions.value) return;
  mergeVisible.value = true;
  mergeCandidates.value = [];
  detectingVersions.value = true;
  try {
    const { data } = await fetchLibraryVersionCandidates(document.value.id);
    mergeCandidates.value = data ?? [];
  } finally {
    detectingVersions.value = false;
  }
}

function handleHeroMore(key: string | number) {
  if (key === 'merge') {
    void openVersionMerge();
  } else if (key === 'recycle') {
    requestRecycle();
  }
}

function versionMoreOptions(version: Api.Library.Version): DropdownOption[] {
  const options: DropdownOption[] = [];

  if (version.id !== document.value?.current_version_id && version.status === 'ready') {
    options.push({ label: '设为当前版本', key: 'current' });
  }

  options.push(
    {
      label: '从这一版导入台账',
      key: 'import',
      disabled: version.status !== 'ready'
    },
    { label: '重新处理', key: 'reprocess' },
    { label: '拆分为独立资料', key: 'split' }
  );

  return options;
}

function handleVersionMore(key: string | number, version: Api.Library.Version) {
  if (key === 'current') {
    requestSetCurrent(version);
  } else if (key === 'import') {
    importToLedger(version);
  } else if (key === 'reprocess') {
    requestReprocess(version);
  } else if (key === 'split') {
    requestSplit(version);
  }
}

function requestMerge(candidate: Api.Library.VersionCandidate) {
  if (!document.value || mergingDocumentId.value) return;
  window.$dialog?.warning({
    title: '并入为历史版本',
    content: `确认把「${document.value.title}」整体并入「${candidate.document.title}」？当前资料的版本、台账依据和审计记录都会保留。`,
    positiveText: '确认并入',
    negativeText: '取消',
    onPositiveClick: async () => {
      if (!document.value) return;
      mergingDocumentId.value = candidate.document.id;
      try {
        const { data, error } = await mergeLibraryDocument(document.value.id, candidate.document.id);
        if (error || !data) return;
        mergeVisible.value = false;
        window.$message?.success('资料已并入，版本关系已重新整理');
        router.push({ name: 'library', params: { id: data.id } });
      } finally {
        mergingDocumentId.value = null;
      }
    }
  });
}

function requestRecycle() {
  if (!document.value) return;

  window.$dialog?.warning({
    title: '移入回收站',
    content: `确认将「${document.value.title}」移入回收站？台账记录不会删除，资料关联仍在回收站保留。`,
    positiveText: '移入回收站',
    negativeText: '取消',
    onPositiveClick: async () => {
      if (!document.value) return;
      const { error } = await recycleLibraryDocument(document.value.id);
      if (error) return;
      window.$message?.success('已移入回收站');
      router.push({ name: 'records_library' });
    }
  });
}

function requestRestore() {
  if (!document.value) return;

  window.$dialog?.warning({
    title: '恢复资料',
    content: `确认恢复「${document.value.title}」？`,
    positiveText: '恢复资料',
    negativeText: '取消',
    onPositiveClick: async () => {
      if (!document.value) return;
      const { error } = await restoreLibraryDocument(document.value.id);
      if (error) return;
      window.$message?.success('资料已恢复');
      await load();
    }
  });
}

function openEdit() {
  if (!document.value) return;
  Object.assign(editForm, {
    title: document.value.title,
    project_id: document.value.project_id ?? null,
    category: document.value.category,
    description: document.value.description ?? ''
  });
  editVisible.value = true;
}

function submitEdit() {
  if (!document.value || saving.value) return;
  const title = editForm.title.trim();
  if (!title) {
    window.$message?.warning('资料标题不能为空');
    return;
  }

  window.$dialog?.warning({
    title: '保存资料信息',
    content: '确认保存标题、项目和说明的修改？历史版本与文件内容不会被改动。',
    positiveText: '保存',
    negativeText: '取消',
    onPositiveClick: async () => {
      if (!document.value) return;
      saving.value = true;
      try {
        const { error } = await updateLibraryDocument(document.value.id, {
          title,
          project_id: editForm.project_id,
          category: editForm.category,
          description: editForm.description.trim() || null
        });
        if (error) return;
        window.$message?.success('资料信息已保存');
        editVisible.value = false;
        await load();
      } finally {
        saving.value = false;
      }
    }
  });
}

function download(version?: Api.Library.Version | null) {
  const target = version ?? currentVersion.value;
  if (target) void downloadLibraryVersion(target.id);
}

function importToLedger(version?: Api.Library.Version | null) {
  const target = version ?? currentVersion.value;
  if (!target || !document.value || creatingImport.value) return;

  window.$dialog?.warning({
    title: '导入到记录台账',
    content: `确认从「${document.value.title}」V${target.version_no} 创建导入任务？解析会进入后台队列，完成后可逐条核对再生成记录；来源会固定在这一版。`,
    positiveText: '继续导入',
    negativeText: '取消',
    onPositiveClick: async () => {
      creatingImport.value = true;
      try {
        const { data, error } = await createImportTasks({
          version_ids: [target.id],
          mode: 'auto',
          project_id: document.value?.project_id ?? null,
          create_worklogs: true
        });
        if (error || !data) return;

        window.$message?.success('导入任务已创建，解析完成后可继续核对');
        const task = data.tasks[0];
        await router.push({
          name: 'records_imports',
          query: {
            batch_id: data.batch_id,
            ...(task ? { task_id: String(task.id) } : {})
          }
        });
      } finally {
        creatingImport.value = false;
      }
    }
  });
}

function openItem(item?: Api.Library.LinkedItem | null) {
  if (item) router.push({ name: 'item', params: { id: item.id } });
}

watch(documentId, () => {
  document.value = null;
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
  <NSpin :show="loading">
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

    <div v-else-if="document" class="library-detail-page" :style="pageStyle">
      <header class="card library-hero">
        <div class="library-hero__identity">
          <div class="library-eyebrow">
            <span class="library-category">
              <i />
              {{ libraryCategoryLabel(document.category) }}
            </span>
            <NTag v-if="document.status === 'recycling'" size="small" type="warning" :bordered="false">
              回收站
            </NTag>
            <span class="text-11px text-muted">{{ document.version_count }} 个版本</span>
            <span class="text-11px text-muted">{{ document.link_count }} 条台账依据</span>
          </div>
          <h1>{{ document.title }}</h1>
          <p v-if="document.description" class="library-description">{{ document.description }}</p>
          <div class="library-meta">
            <span><SvgIcon icon="mdi:folder-outline" />{{ document.project?.name ?? '未归类项目' }}</span>
            <span><SvgIcon icon="mdi:account-outline" />{{ document.uploader?.display_name ?? '未知上传人' }}</span>
            <span><SvgIcon icon="mdi:clock-outline" />{{ formatDateTime(document.updated_at) }} 更新</span>
          </div>
        </div>

        <div v-if="canManage" class="library-hero__actions">
          <NButton size="small" secondary @click="openEdit">
            <template #icon><SvgIcon icon="mdi:pencil-outline" /></template>
            编辑信息
          </NButton>
          <NButton
            v-if="document.status === 'active'"
            size="small"
            type="primary"
            @click="openUpload"
          >
            <template #icon><SvgIcon icon="mdi:upload-outline" /></template>
            上传新版本
          </NButton>
          <NButton v-else size="small" type="primary" secondary @click="requestRestore">恢复资料</NButton>
          <NDropdown
            v-if="heroMoreOptions.length"
            trigger="click"
            :options="heroMoreOptions"
            @select="handleHeroMore"
          >
            <NButton size="small" secondary :loading="detectingVersions">
              <template #icon><SvgIcon icon="mdi:dots-horizontal" /></template>
              更多
            </NButton>
          </NDropdown>
        </div>
      </header>

      <div class="library-layout">
        <main class="library-main">
          <section class="card library-section">
            <div class="library-section__head">
              <h2>版本历史</h2>
              <span class="text-11px text-muted">记录关联固定到具体版本，不随“当前版本”变化</span>
            </div>

            <div class="version-list">
              <article
                v-for="version in activeVersions"
                :key="version.id"
                class="version-row"
                :class="{ 'version-row--current': version.id === document.current_version_id }"
              >
                <div class="version-marker">
                  <span>V{{ version.version_no }}</span>
                  <i v-if="version.id === document.current_version_id" />
                </div>
                <div class="version-main">
                  <div class="flex flex-wrap items-center gap-6px">
                    <strong :title="version.original_filename">{{ version.original_filename }}</strong>
                    <NTag size="tiny" :type="versionStatusType(version.status)" :bordered="false">
                      {{ VERSION_STATUS_LABELS[version.status] ?? version.status }}
                    </NTag>
                    <NTag v-if="version.id === document.current_version_id" size="tiny" type="info" :bordered="false">
                      当前版本
                    </NTag>
                  </div>
                  <p class="version-note">
                    {{ version.version_note || '无版本说明' }}
                  </p>
                  <div class="version-facts">
                    <span>{{ version.extension.replace('.', '').toUpperCase() }}</span>
                    <span>{{ formatFileSize(version.size) }}</span>
                    <span>{{ version.uploader?.display_name ?? '未知上传人' }}</span>
                    <span>{{ formatDateTime(version.created_at) }}</span>
                    <span>OCR {{ OCR_STATUS_LABELS[version.ocr_status] ?? version.ocr_status }}</span>
                    <span>{{ INDEX_STATUS_LABELS[version.index_status] ?? `索引 ${version.index_status}` }}</span>
                  </div>
                  <p v-if="version.match_score" class="version-match">
                    归并判断 {{ Math.round(version.match_score * 100) }}%
                  </p>
                </div>
                <div class="version-actions">
                  <NButton size="tiny" @click="preview(version.id)">预览</NButton>
                  <NButton size="tiny" quaternary @click="download(version)">下载</NButton>
                  <NDropdown
                    trigger="click"
                    :options="versionMoreOptions(version)"
                    @select="key => handleVersionMore(key, version)"
                  >
                    <NButton size="tiny" quaternary :loading="actionPending === version.id">更多</NButton>
                  </NDropdown>
                </div>
              </article>
            </div>
          </section>

          <section class="card library-section">
            <div class="library-section__head">
              <h2>资料动态</h2>
              <span class="text-11px text-muted">{{ document.events.length }} 条记录</span>
            </div>

            <div v-if="!document.events.length" class="library-empty">还没有资料动态。</div>
            <ol v-else class="event-list">
              <li v-for="event in document.events" :key="event.id">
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

        <aside class="library-rail">
          <section class="card library-section current-card">
            <div class="library-section__head">
              <h2>当前版本</h2>
            </div>
            <template v-if="currentVersion">
              <div class="current-version-summary">
                <span class="current-version-badge">V{{ currentVersion.version_no }}</span>
                <div class="current-version-copy">
                  <p class="current-version-file">{{ currentVersion.original_filename }}</p>
                  <p class="current-version-meta">
                    {{ formatFileSize(currentVersion.size) }}
                    · {{ VERSION_STATUS_LABELS[currentVersion.status] ?? currentVersion.status }}
                    · {{ formatDateTime(currentVersion.created_at) }}
                  </p>
                </div>
              </div>
              <div class="current-actions">
                <NButton size="small" type="primary" @click="preview(currentVersion.id)">
                  <template #icon><SvgIcon icon="mdi:eye-outline" /></template>
                  在线预览
                </NButton>
                <NButton size="small" @click="download(currentVersion)">下载原文件</NButton>
                <NButton
                  v-if="canManage"
                  class="current-actions__wide"
                  size="small"
                  secondary
                  type="primary"
                  :loading="creatingImport"
                  @click="importToLedger(currentVersion)"
                >
                  <template #icon><SvgIcon icon="mdi:database-arrow-right-outline" /></template>
                  导入到记录台账
                </NButton>
              </div>
            </template>
            <div v-else class="library-empty">还没有可用版本。</div>
          </section>

          <section id="library-links" class="card library-section scroll-mt-16px">
            <div class="library-section__head">
              <h2>关联台账</h2>
              <span class="text-11px text-muted">{{ links.length }}</span>
            </div>

            <div v-if="!links.length" class="library-empty">
              这份资料还没有被台账记录引用。可以从某一版直接导入，或到记录详情里关联。
            </div>
            <ul v-else class="link-list">
              <li v-for="link in links" :key="link.id">
                <button type="button" @click="openItem(link.item)">
                  <span class="link-code">{{ link.item?.code ?? `#${link.item_id}` }}</span>
                  <strong>{{ link.item?.title ?? '已删除记录' }}</strong>
                  <small>
                    V{{ link.version?.version_no ?? '?' }} · {{ libraryRelationLabel(link.relation_type) }}
                    <template v-if="formatLocator(link.locator)"> · {{ formatLocator(link.locator) }}</template>
                  </small>
                </button>
              </li>
            </ul>
          </section>
        </aside>
      </div>

      <LibraryUploadDialog
        v-model:visible="uploadVisible"
        :target-document-id="document.id"
        :default-project-id="document.project_id"
        :default-category="document.category"
        @uploaded="load"
      />
      <LibraryPreviewDialog
        v-model:visible="previewVisible"
        :document-id="document.id"
        :version-id="previewVersionId"
      />
      <NModal
        v-model:show="editVisible"
        preset="card"
        title="编辑资料信息"
        :style="{ width: 'min(620px, calc(100vw - 32px))' }"
      >
        <div class="grid gap-14px">
          <NFormItem label="资料标题" :show-feedback="false">
            <NInput v-model:value="editForm.title" maxlength="255" />
          </NFormItem>
          <div class="grid gap-12px sm:grid-cols-2">
            <NFormItem label="所属项目" :show-feedback="false">
              <NSelect
                v-model:value="editForm.project_id"
                clearable
                filterable
                :options="metaStore.projectOptions"
                placeholder="未归类"
              />
            </NFormItem>
            <NFormItem label="资料类型" :show-feedback="false">
              <NSelect v-model:value="editForm.category" :options="LIBRARY_CATEGORY_OPTIONS" />
            </NFormItem>
          </div>
          <NFormItem label="资料说明" :show-feedback="false">
            <NInput
              v-model:value="editForm.description"
              type="textarea"
              :autosize="{ minRows: 3, maxRows: 7 }"
              maxlength="2000"
              show-count
            />
          </NFormItem>
        </div>
        <template #footer>
          <div class="flex justify-end gap-8px">
            <NButton :disabled="saving" @click="editVisible = false">取消</NButton>
            <NButton type="primary" :loading="saving" @click="submitEdit">保存</NButton>
          </div>
        </template>
      </NModal>
      <NModal
        v-model:show="mergeVisible"
        preset="card"
        title="版本关系检测"
        :style="{ width: 'min(720px, calc(100vw - 32px))' }"
      >
        <div class="merge-dialog">
          <p class="merge-dialog__intro">
            重新比对资料库中的其他文件。选择正确资料后，当前资料的版本、台账依据和审计记录会整体并入。
          </p>
          <div v-if="detectingVersions" class="merge-dialog__state">
            <NSpin size="small" />
            <span>正在比对文件名、正文、结构和语义相似度…</span>
          </div>
          <div v-else-if="mergeCandidates.length" class="merge-candidate-list">
            <article
              v-for="candidate in mergeCandidates"
              :key="candidate.document.id"
              class="merge-candidate"
            >
              <div class="merge-candidate__main">
                <strong>{{ candidate.document.title }}</strong>
                <span>{{ candidate.document.current_version?.original_filename ?? '暂无当前版本' }}</span>
                <small>
                  {{ candidate.document.project?.name ?? '未归类项目' }} ·
                  {{ candidate.document.version_count }} 个版本
                </small>
              </div>
              <div class="merge-candidate__scores">
                <span>综合 {{ Math.round(candidate.score * 100) }}%</span>
                <span>正文 {{ Math.round(candidate.content_score * 100) }}%</span>
                <span>文件名 {{ Math.round(candidate.name_score * 100) }}%</span>
              </div>
              <NButton
                size="small"
                type="primary"
                secondary
                :loading="mergingDocumentId === candidate.document.id"
                :disabled="mergingDocumentId !== null"
                @click="requestMerge(candidate)"
              >
                并入为版本
              </NButton>
            </article>
          </div>
          <div v-else class="merge-dialog__state">
            <SvgIcon icon="mdi:source-branch-check" />
            <span>没有发现需要人工确认的疑似版本。</span>
          </div>
        </div>
        <template #footer>
          <div class="flex justify-end">
            <NButton @click="mergeVisible = false">关闭</NButton>
          </div>
        </template>
      </NModal>
    </div>
  </NSpin>
</template>

<style scoped>
.library-detail-page {
  display: flex;
  min-width: 0;
  flex-direction: column;
  gap: 10px;
  --library-soft: color-mix(in srgb, var(--library-accent) 9%, var(--th-panel));
  --library-line: color-mix(in srgb, var(--library-accent) 22%, var(--th-line));
  --library-shadow:
    0 1px 2px color-mix(in srgb, var(--th-ink) 4%, transparent),
    0 14px 34px -30px color-mix(in srgb, var(--th-ink) 38%, transparent);
}

.library-hero {
  position: relative;
  display: flex;
  flex-wrap: wrap;
  align-items: flex-start;
  justify-content: space-between;
  gap: 14px;
  overflow: hidden;
  padding: 15px 18px 14px;
  background:
    radial-gradient(circle at 92% 8%, color-mix(in srgb, var(--library-accent) 12%, transparent), transparent 38%),
    var(--th-panel);
  box-shadow: var(--library-shadow);
}

.library-hero::before {
  position: absolute;
  top: 0;
  bottom: 0;
  left: 0;
  width: 4px;
  background: var(--library-accent);
  content: '';
}

.library-hero__identity {
  min-width: 0;
  flex: 1;
}

.library-eyebrow {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 7px;
}

.library-category {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  color: var(--library-accent);
  font-size: 11px;
  font-weight: 650;
  letter-spacing: 0.04em;
}

.library-category i {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: var(--library-accent);
}

.library-hero h1 {
  max-width: 880px;
  margin: 6px 0 0;
  color: var(--th-ink);
  font-size: clamp(18px, 1.45vw, 21px);
  font-weight: 650;
  letter-spacing: -0.025em;
  line-height: 1.42;
  text-wrap: pretty;
}

.library-description {
  max-width: 820px;
  margin: 5px 0 0;
  color: var(--th-ink-soft);
  font-size: 12.5px;
  line-height: 1.65;
  white-space: pre-wrap;
}

.library-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 6px 14px;
  margin-top: 7px;
  color: var(--th-muted);
  font-size: 11px;
}

.library-meta span {
  display: inline-flex;
  align-items: center;
  gap: 5px;
}

.library-hero__actions {
  display: flex;
  flex-wrap: wrap;
  justify-content: flex-end;
  gap: 6px;
}

.library-layout {
  display: grid;
  min-width: 0;
  grid-template-columns: minmax(0, 1fr) 296px;
  gap: 10px;
  align-items: start;
}

.library-main,
.library-rail {
  display: flex;
  min-width: 0;
  flex-direction: column;
  gap: 10px;
}

.library-section {
  min-width: 0;
  overflow: hidden;
  box-shadow: var(--library-shadow);
}

.library-section__head {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 6px 10px;
  padding: 8px 13px 7px;
  border-bottom: 1px solid var(--th-line);
}

.library-section__head h2 {
  margin: 0;
  color: var(--th-ink);
  font-size: 14px;
  font-weight: 650;
  line-height: 1.35;
}

.version-list {
  padding: 2px 13px 5px;
}

.version-row {
  position: relative;
  display: grid;
  grid-template-columns: 48px minmax(0, 1fr) auto;
  gap: 9px;
  padding: 11px 0;
  border-bottom: 1px dashed var(--th-line);
}

.version-row:last-child {
  border-bottom: 0;
}

.version-row--current {
  margin: 4px -8px 0;
  padding: 10px 8px;
  border: 1px solid var(--library-line);
  border-radius: 9px;
  background: color-mix(in srgb, var(--library-soft) 72%, transparent);
}

.version-marker {
  display: flex;
  align-items: center;
  gap: 5px;
  align-self: start;
  color: var(--library-accent);
  font-family: var(--th-font-mono, monospace);
  font-size: 11px;
  font-weight: 650;
}

.version-marker i {
  width: 5px;
  height: 5px;
  border-radius: 50%;
  background: var(--th-success);
}

.version-main {
  min-width: 0;
}

.version-main strong {
  overflow: hidden;
  max-width: min(100%, 500px);
  color: var(--th-ink);
  font-size: 12.5px;
  font-weight: 600;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.version-note {
  margin: 3px 0 0;
  color: var(--th-ink-soft);
  font-size: 11.5px;
  line-height: 1.55;
}

.version-facts {
  display: flex;
  flex-wrap: wrap;
  gap: 4px 9px;
  margin-top: 4px;
  color: var(--th-muted);
  font-size: 10.5px;
  font-variant-numeric: tabular-nums;
}

.version-match {
  margin: 3px 0 0;
  color: var(--th-warn);
  font-size: 10.5px;
}

.version-actions {
  display: flex;
  min-width: 112px;
  flex-wrap: wrap;
  align-content: flex-start;
  justify-content: flex-end;
  gap: 4px;
}

.library-rail {
  position: sticky;
  top: 58px;
  max-height: calc(100vh - 78px);
  overflow-y: auto;
  scrollbar-color: var(--th-line-strong) transparent;
  scrollbar-width: thin;
}

.current-card {
  background:
    linear-gradient(145deg, var(--library-soft), transparent 70%),
    var(--th-panel);
}

.current-version-summary {
  display: flex;
  min-width: 0;
  align-items: flex-start;
  gap: 9px;
  padding: 11px 13px 10px;
}

.current-version-badge {
  display: grid;
  min-width: 34px;
  height: 28px;
  flex: 0 0 auto;
  place-items: center;
  border: 1px solid var(--library-line);
  border-radius: 7px;
  background: var(--th-panel);
  color: var(--library-accent);
  font-family: var(--th-font-mono, monospace);
  font-size: 11.5px;
  font-weight: 700;
  letter-spacing: -0.02em;
}

.current-version-copy {
  min-width: 0;
  flex: 1;
}

.current-version-file {
  overflow: hidden;
  margin: 0;
  color: var(--th-ink-soft);
  font-size: 12px;
  line-height: 1.5;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.current-version-meta {
  margin: 3px 0 0;
  color: var(--th-muted);
  font-size: 10.5px;
  font-variant-numeric: tabular-nums;
  line-height: 1.5;
}

.current-actions {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 6px;
  padding: 0 13px 13px;
}

.current-actions :deep(.n-button) {
  width: 100%;
  height: 26px;
  padding: 0 9px;
  font-size: 11.5px;
}

.current-actions :deep(.n-button__icon) {
  font-size: 14px;
}

.current-actions__wide {
  grid-column: 1 / -1;
}

.link-list {
  display: flex;
  flex-direction: column;
  gap: 6px;
  margin: 0;
  padding: 8px 10px 10px;
  list-style: none;
}

.link-list button {
  display: flex;
  width: 100%;
  min-width: 0;
  cursor: pointer;
  flex-direction: column;
  align-items: flex-start;
  gap: 2px;
  padding: 8px 9px;
  border: 1px solid var(--th-line);
  border-radius: 7px;
  background: var(--th-panel);
  text-align: left;
}

.link-list button:hover {
  border-color: var(--library-line);
  background: var(--library-soft);
}

.link-code {
  color: var(--library-accent);
  font-family: var(--th-font-mono, monospace);
  font-size: 10.5px;
}

.link-list strong {
  overflow: hidden;
  width: 100%;
  color: var(--th-ink);
  font-size: 12px;
  font-weight: 600;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.link-list small {
  color: var(--th-muted);
  font-size: 10.5px;
}

.event-list {
  display: flex;
  flex-direction: column;
  margin: 0;
  padding: 7px 13px 10px;
  list-style: none;
}

.event-list li {
  position: relative;
  display: flex;
  gap: 9px;
  padding: 7px 0;
}

.event-dot {
  width: 7px;
  height: 7px;
  flex: 0 0 auto;
  margin-top: 5px;
  border-radius: 50%;
  background: var(--library-accent);
  box-shadow: 0 0 0 3px var(--library-soft);
}

.event-list strong {
  color: var(--th-ink-soft);
  font-size: 11.5px;
}

.event-list p {
  margin: 1px 0;
  color: var(--th-ink);
  font-size: 12px;
}

.event-list small {
  color: var(--th-muted);
  font-size: 10.5px;
}

.library-empty {
  padding: 14px 13px;
  color: var(--th-muted);
  font-size: 12px;
  line-height: 1.65;
}

.merge-dialog {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.merge-dialog__intro {
  margin: 0;
  color: var(--th-muted);
  font-size: 12px;
  line-height: 1.7;
}

.merge-dialog__state {
  display: flex;
  min-height: 88px;
  align-items: center;
  justify-content: center;
  gap: 9px;
  border: 1px dashed var(--th-line-strong);
  border-radius: 9px;
  color: var(--th-muted);
  font-size: 12px;
}

.merge-candidate-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.merge-candidate {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 10px 14px;
  padding: 12px;
  border: 1px solid var(--th-line);
  border-radius: 9px;
  background: var(--th-panel);
}

.merge-candidate__main {
  display: flex;
  min-width: 220px;
  flex: 1 1 280px;
  flex-direction: column;
  gap: 3px;
}

.merge-candidate__main strong {
  overflow: hidden;
  color: var(--th-ink);
  font-size: 13px;
  font-weight: 650;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.merge-candidate__main span {
  overflow: hidden;
  color: var(--th-ink-soft);
  font-size: 11px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.merge-candidate__main small {
  color: var(--th-muted);
  font-size: 10px;
}

.merge-candidate__scores {
  display: flex;
  flex-wrap: wrap;
  gap: 5px;
}

.merge-candidate__scores span {
  padding: 3px 7px;
  border-radius: 999px;
  background: var(--th-sunken);
  color: var(--th-ink-soft);
  font-size: 10px;
  font-variant-numeric: tabular-nums;
}

@media (max-width: 1023px) {
  .library-layout {
    grid-template-columns: minmax(0, 1fr);
  }

  .library-rail {
    position: static;
    max-height: none;
    overflow: visible;
  }
}

@media (max-width: 640px) {
  .library-hero {
    padding: 15px 16px;
  }

  .library-hero__actions {
    width: 100%;
    justify-content: flex-start;
  }

  .version-row {
    grid-template-columns: 44px minmax(0, 1fr);
  }

  .version-actions {
    grid-column: 2;
    min-width: 0;
    justify-content: flex-start;
  }
}
</style>
