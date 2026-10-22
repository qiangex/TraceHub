<script setup lang="ts">
import { computed } from 'vue';
import type { UploadCustomRequestOptions } from 'naive-ui';
import { RECORD_WRITE_MENU_KEYS } from '@/constants/menu-access';
import { useAuth } from '@/hooks/business/auth';
import { deleteAttachment, uploadAttachment } from '@/service/api';

defineOptions({
  name: 'ItemAttachmentPanel'
});

/** 附件面板：上传走自定义请求（带登录态），删除前确认。 */
const props = defineProps<{ itemId: number; attachments: Api.Attachment.ListItem[] }>();

const emit = defineEmits<{ changed: [] }>();
const { hasMenuAccess } = useAuth();
const canManageAttachments = computed(() => hasMenuAccess(RECORD_WRITE_MENU_KEYS));

async function uploadFile(options: UploadCustomRequestOptions) {
  const raw = options.file.file;

  if (!raw) return;

  const { error } = await uploadAttachment(props.itemId, raw);

  if (error) return;

  window.$message?.success('已上传');
  emit('changed');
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
  <section class="card-pad">
    <div class="mb-12px flex items-center justify-between gap-12px">
      <h3 class="m-0 shrink-0 text-14px font-600 text-ink">附件</h3>
      <NUpload
        v-if="canManageAttachments"
        class="shrink-0"
        style="width: auto"
        :show-file-list="false"
        :custom-request="uploadFile"
      >
        <NButton size="small" secondary>
          <template #icon><SvgIcon icon="mdi:upload" /></template>
          上传
        </NButton>
      </NUpload>
    </div>

    <p v-if="!attachments.length" class="m-0 text-13px text-muted">暂无附件</p>
    <div v-else class="max-h-220px overflow-y-auto">
      <ul class="m-0 list-none p-0 text-13px">
        <li v-for="file in attachments" :key="file.id" class="flex items-center gap-6px py-6px">
          <SvgIcon icon="mdi:paperclip" class="shrink-0 text-muted" />
          <a class="min-w-0 flex-1 truncate" :href="file.url" target="_blank" rel="noopener noreferrer">
            {{ file.filename }}
          </a>
          <span class="shrink-0 text-12px tabular-nums text-muted">{{ sizeInKb(file.size) }}</span>
          <NButton
            v-if="canManageAttachments"
            size="tiny"
            quaternary
            type="error"
            class="shrink-0"
            @click="removeAttachment(file.id)"
          >
            删除
          </NButton>
        </li>
      </ul>
    </div>
  </section>
</template>

<style scoped></style>
