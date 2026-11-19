<script setup lang="ts">
import { computed, ref } from 'vue';
import type { UploadCustomRequestOptions } from 'naive-ui';
import { ITEM_WRITE_MENU_KEYS } from '@/constants/menu-access';
import { PERM_ATTACHMENT_ADD, PERM_ATTACHMENT_REMOVE } from '@/constants/permissions';
import { useAuth } from '@/hooks/business/use-auth';
import { deleteAttachment, downloadAttachment, uploadAttachment } from '@/service/api';
import { downloadBlob } from '@/utils/common';
import { isPreviewableAttachment } from '@/utils/preview';

defineOptions({
  name: 'ItemAttachmentPanel'
});

/** 附件面板：上传走自定义请求（带登录态），删除前确认。 */
const props = defineProps<{ itemId: number; attachments: Api.Attachment.ListItem[] }>();

const emit = defineEmits<{ changed: [] }>();
const { hasAuth, hasMenuAccess } = useAuth();
const previewTarget = ref<Api.Attachment.ListItem | null>(null);
const previewVisible = ref(false);
const canUploadAttachments = computed(
  () => hasMenuAccess(ITEM_WRITE_MENU_KEYS) && hasAuth(PERM_ATTACHMENT_ADD)
);
const canRemoveAttachments = computed(
  () => hasMenuAccess(ITEM_WRITE_MENU_KEYS) && hasAuth(PERM_ATTACHMENT_REMOVE)
);

async function uploadFile(options: UploadCustomRequestOptions) {
  const raw = options.file.file;

  if (!raw) return;

  const { error } = await uploadAttachment(props.itemId, raw);

  if (error) return;

  window.$message?.success('已上传');
  emit('changed');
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

function removeAttachment(id: number) {
  window.$dialog?.warning({
    title: '删除附件',
    content: '确认删除这个附件？',
    positiveText: '删除',
    negativeText: '取消',
    onPositiveClick: async () => {
      const { error } = await deleteAttachment(id);

      if (error) return;

      window.$message?.success('已删除');
      emit('changed');
    }
  });
}

function sizeInKb(size: number) {
  return `${Math.max(1, Math.round(size / 1024))} KB`;
}
</script>

<template>
  <section class="item-panel__section attachment-panel">
    <div class="attachment-head">
      <div class="attachment-head__identity">
        <span class="attachment-head__icon">
          <SvgIcon icon="mdi:paperclip" />
        </span>
        <div class="flex items-baseline gap-7px">
          <h3 class="m-0 text-13px font-600 text-ink">附件</h3>
          <span class="text-11px tabular-nums text-muted">{{ attachments.length }} 个</span>
        </div>
      </div>
      <NUpload
        v-if="canUploadAttachments"
        class="shrink-0"
        style="width: auto"
        :show-file-list="false"
        :custom-request="uploadFile"
      >
        <NButton size="tiny" type="primary" secondary>
          <template #icon><SvgIcon icon="mdi:upload" /></template>
          上传
        </NButton>
      </NUpload>
    </div>

    <div class="attachment-body">
      <div v-if="!attachments.length" class="attachment-empty">
        <span class="attachment-empty__icon">
          <SvgIcon icon="mdi:file-outline" />
        </span>
        <div>
          <p>暂无附件</p>
          <span>需要补充材料时，可从右上角上传。</span>
        </div>
      </div>

      <div v-else class="attachment-scroll">
        <ul class="attachment-list">
          <li v-for="file in attachments" :key="file.id" class="attachment-row">
            <span class="attachment-row__icon">
              <SvgIcon icon="mdi:file-document-outline" />
            </span>
            <button
              type="button"
              class="attachment-row__main"
              :title="file.filename"
              @click="openFile(file)"
            >
              <span>{{ file.filename }}</span>
              <small>{{ sizeInKb(file.size) }}</small>
            </button>
            <NButton
              v-if="isPreviewableAttachment(file.content_type)"
              size="tiny"
              quaternary
              :title="`下载 ${file.filename}`"
              @click="downloadFile(file)"
            >
              <template #icon><SvgIcon icon="mdi:download-outline" /></template>
              下载
            </NButton>
            <NButton
              v-if="canRemoveAttachments"
              size="tiny"
              quaternary
              type="error"
              class="attachment-row__delete"
              @click="removeAttachment(file.id)"
            >
              删除
            </NButton>
          </li>
        </ul>
      </div>
    </div>

    <AttachmentPreviewDialog v-model:visible="previewVisible" :attachment="previewTarget" />
  </section>
</template>

