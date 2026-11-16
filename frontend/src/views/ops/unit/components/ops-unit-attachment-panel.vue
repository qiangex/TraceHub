<script setup lang="ts">
import { computed, ref } from 'vue';
import type { UploadCustomRequestOptions } from 'naive-ui';
import {
  deleteOpsAttachment,
  downloadOpsAttachment,
  restoreOpsAttachment,
  uploadOpsAttachments
} from '@/service/api';
import { useAuth } from '@/hooks/business/use-auth';
import { OPS_MENU_KEYS } from '@/constants/menu-access';
import {
  PERM_OPS_ATTACHMENT_ADD,
  PERM_OPS_ATTACHMENT_REMOVE,
  PERM_OPS_UNIT_DELETE_APPROVE
} from '@/constants/permissions';
import { downloadBlob, formatDateTime } from '@/utils/common';
import { formatOpsFileSize } from '@/utils/ops';
import { isPreviewableAttachment } from '@/utils/preview';
import OpsUnitPreviewDialog from './ops-unit-preview-dialog.vue';

defineOptions({
  name: 'OpsUnitAttachmentPanel'
});

const props = defineProps<{
  unitId: number;
  attachments: Api.Ops.Attachment[];
  unitLocked: boolean;
  unitPending: boolean;
  unitDeleted: boolean;
}>();
const emit = defineEmits<{ changed: [] }>();

const { hasAuth, hasMenuAccess } = useAuth();
const showDeleted = ref(false);
const previewTarget = ref<Api.Ops.Attachment | null>(null);
const previewVisible = ref(false);
const uploading = ref(false);
const pendingUploads: UploadCustomRequestOptions[] = [];
let flushScheduled = false;

const isAdmin = computed(() => hasAuth(PERM_OPS_UNIT_DELETE_APPROVE));
const canUpload = computed(
  () =>
    hasMenuAccess(OPS_MENU_KEYS) &&
    hasAuth(PERM_OPS_ATTACHMENT_ADD) &&
    !props.unitPending &&
    !props.unitDeleted
);
const canRemove = computed(
  () =>
    hasMenuAccess(OPS_MENU_KEYS) &&
    hasAuth(PERM_OPS_ATTACHMENT_REMOVE) &&
    !props.unitPending &&
    !props.unitDeleted &&
    (!props.unitLocked || isAdmin.value)
);
const canRestore = computed(
  () =>
    hasMenuAccess(OPS_MENU_KEYS) &&
    hasAuth(PERM_OPS_ATTACHMENT_ADD) &&
    !props.unitPending &&
    !props.unitDeleted
);
const activeCount = computed(() => props.attachments.filter(item => !item.deleted_at).length);
const deletedCount = computed(() => props.attachments.filter(item => item.deleted_at).length);
const rows = computed(() =>
  showDeleted.value ? props.attachments : props.attachments.filter(item => !item.deleted_at)
);

function queueUploadFiles(options: UploadCustomRequestOptions) {
  if (!options.file.file) {
    options.onError();
    return;
  }
  pendingUploads.push(options);
  if (flushScheduled) return;

  flushScheduled = true;
  queueMicrotask(() => void flushUploadBatch());
}

async function flushUploadBatch() {
  flushScheduled = false;
  const batch = pendingUploads.splice(0);
  const uploads = batch.flatMap(options => {
    const file = options.file.file;
    if (!file) {
      options.onError();
      return [];
    }
    return [{ file, options }];
  });
  if (!uploads.length) return;

  uploading.value = true;
  try {
    const { error } = await uploadOpsAttachments(
      props.unitId,
      uploads.map(item => item.file)
    );
    if (error) {
      uploads.forEach(item => item.options.onError());
      return;
    }

    uploads.forEach(item => item.options.onFinish());
    const count = uploads.length;
    window.$message?.success(count > 1 ? `已上传 ${count} 个附件` : '附件已上传');
    emit('changed');
  } finally {
    uploading.value = false;
  }
}

function preview(attachment: Api.Ops.Attachment) {
  previewTarget.value = attachment;
  previewVisible.value = true;
}

async function download(attachment: Api.Ops.Attachment) {
  const { blob, filename } = await downloadOpsAttachment(attachment.id);
  if (blob) downloadBlob(blob, filename ?? attachment.filename);
}

function confirmRemove(attachment: Api.Ops.Attachment) {
  window.$dialog?.warning({
    title: '删除附件',
    content: `确认把「${attachment.filename}」移入附件回收站？`,
    positiveText: '确认',
    negativeText: '取消',
    onPositiveClick: async () => {
      const { error } = await deleteOpsAttachment(attachment.id);
      if (error) return;
      window.$message?.success('附件已移入回收站');
      emit('changed');
    }
  });
}

function confirmRestore(attachment: Api.Ops.Attachment) {
  window.$dialog?.warning({
    title: '恢复附件',
    content: `确认恢复「${attachment.filename}」？`,
    positiveText: '确认',
    negativeText: '取消',
    onPositiveClick: async () => {
      const { error } = await restoreOpsAttachment(attachment.id);
      if (error) return;
      window.$message?.success('附件已恢复');
      emit('changed');
    }
  });
}

function fileTone(attachment: Api.Ops.Attachment) {
  if (attachment.deleted_at) return 'var(--th-muted)';
  const type = attachment.content_type ?? '';
  if (type.startsWith('image/')) return 'var(--th-info)';
  if (type === 'application/pdf') return 'var(--th-danger)';
  if (type.includes('spreadsheet') || type.includes('excel')) return 'var(--th-success)';
  return 'var(--th-warn)';
}
</script>

<template>
  <section class="ops-tab-panel">
    <header class="ops-tab-panel__head">
      <div class="ops-tab-panel__title">
        <span class="ops-tab-panel__icon"><SvgIcon icon="mdi:paperclip" /></span>
        <div>
          <h2>附件</h2>
          <p>材料直接挂接到单位下；图片、PDF、Word、Excel、PowerPoint、文本和 CSV 可在线预览。</p>
        </div>
      </div>
      <div class="flex shrink-0 items-center gap-10px whitespace-nowrap">
        <NCheckbox v-if="deletedCount" v-model:checked="showDeleted" size="small">
          显示已删除（{{ deletedCount }}）
        </NCheckbox>
        <NUpload
          v-if="canUpload"
          multiple
          :show-file-list="false"
          :disabled="uploading"
          :custom-request="queueUploadFiles"
          accept=".png,.jpg,.jpeg,.gif,.webp,.svg,.pdf,.txt,.md,.markdown,.csv,.html,.htm,.xhtml,.doc,.docx,.xls,.xlsx,.ppt,.pptx,.zip,.7z,.rar,.tar,.gz"
        >
          <NButton size="small" type="primary" :loading="uploading">
            <template #icon><SvgIcon icon="mdi:upload" /></template>
            上传附件
          </NButton>
        </NUpload>
      </div>
    </header>

    <NAlert v-if="props.unitDeleted" class="mx-16px mt-12px" type="warning" :bordered="false">
      单位在回收站中，附件恢复、删除和上传已冻结；恢复单位后可继续维护。
    </NAlert>
    <NAlert v-else-if="props.unitPending" class="mx-16px mt-12px" type="warning" :bordered="false">
      单位正在等待管理员确认删除，附件操作已冻结。
    </NAlert>

    <div v-if="!rows.length" class="ops-attachment-empty">
      <span class="ops-attachment-empty__icon"><SvgIcon icon="mdi:file-outline" /></span>
      <div>
        <strong>{{ activeCount ? '没有匹配的附件' : '暂无附件' }}</strong>
        <p>可一次选择多个部署文档、验收材料、拓扑图或备份说明。</p>
      </div>
    </div>

    <div v-else class="ops-attachment-list">
      <article
        v-for="attachment in rows"
        :key="attachment.id"
        class="ops-attachment-row"
        :class="{ 'is-deleted': attachment.deleted_at }"
      >
        <span class="ops-attachment-row__icon" :style="{ color: fileTone(attachment) }">
          <SvgIcon :icon="attachment.content_type?.startsWith('image/') ? 'mdi:image-outline' : 'mdi:file-document-outline'" />
        </span>
        <div class="ops-attachment-row__main">
          <div class="flex min-w-0 items-center gap-7px">
            <strong class="truncate" :title="attachment.filename">{{ attachment.filename }}</strong>
            <NTag v-if="attachment.deleted_at" size="tiny" :bordered="false">已删除</NTag>
            <NTag
              v-else-if="!isPreviewableAttachment(attachment.content_type)"
              size="tiny"
              :bordered="false"
              type="warning"
            >
              仅下载
            </NTag>
          </div>
          <small>
            {{ formatOpsFileSize(attachment.size) }}
            · {{ attachment.content_type ?? '未知类型' }}
            · {{ attachment.uploader?.display_name ?? '未知上传人' }}
            · {{ formatDateTime(attachment.created_at) }}
          </small>
        </div>
        <div class="ops-attachment-row__actions">
          <NButton
            v-if="!attachment.deleted_at && isPreviewableAttachment(attachment.content_type)"
            size="tiny"
            quaternary
            @click="preview(attachment)"
          >
            <template #icon><SvgIcon icon="mdi:eye-outline" /></template>
            预览
          </NButton>
          <NButton v-if="!attachment.deleted_at" size="tiny" quaternary @click="download(attachment)">
            <template #icon><SvgIcon icon="mdi:download-outline" /></template>
            下载
          </NButton>
          <NButton
            v-if="!attachment.deleted_at && canRemove"
            size="tiny"
            quaternary
            type="error"
            @click="confirmRemove(attachment)"
          >
            删除
          </NButton>
          <NButton
            v-if="attachment.deleted_at && canRestore"
            size="tiny"
            quaternary
            type="primary"
            @click="confirmRestore(attachment)"
          >
            恢复
          </NButton>
        </div>
      </article>
    </div>

    <OpsUnitPreviewDialog v-model:visible="previewVisible" :attachment="previewTarget" />
  </section>
</template>
