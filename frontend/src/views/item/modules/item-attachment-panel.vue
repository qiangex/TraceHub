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
  <section class="record-panel__section attachment-panel">
    <div class="attachment-head">
      <div class="attachment-head__identity">
        <span class="attachment-head__icon">
          <SvgIcon icon="mdi:paperclip" />
        </span>
        <div class="flex items-baseline gap-7px">
          <h3 class="m-0 text-14px font-650 text-ink">附件</h3>
          <span class="text-11px tabular-nums text-muted">{{ attachments.length }} 个</span>
        </div>
      </div>
      <NUpload
        v-if="canManageAttachments"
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
            <a
              class="attachment-row__main"
              :href="file.url"
              target="_blank"
              rel="noopener noreferrer"
              :title="file.filename"
            >
              <span>{{ file.filename }}</span>
              <small>{{ sizeInKb(file.size) }}</small>
            </a>
            <NButton
              v-if="canManageAttachments"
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
  </section>
</template>

<style scoped>
.attachment-panel {
  display: flex;
  flex-direction: column;
  overflow: hidden;
}

.attachment-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 10px;
  padding: 11px 16px 10px;
  border-bottom: 1px solid var(--th-line);
  background: var(--th-panel);
}

.attachment-head__identity {
  display: flex;
  min-width: 0;
  align-items: center;
  gap: 9px;
}

.attachment-head__icon {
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

.attachment-empty {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 12px;
  border: 1px dashed var(--th-line-strong);
  border-radius: 8px;
  background: color-mix(in srgb, var(--th-panel) 58%, transparent);
}

.attachment-empty__icon {
  display: grid;
  width: 30px;
  height: 34px;
  flex: 0 0 auto;
  place-items: center;
  border-radius: 6px;
  background: var(--th-panel);
  color: var(--th-muted);
  font-size: 17px;
}

.attachment-empty p {
  margin: 0;
  color: var(--th-ink-soft);
  font-size: 11.5px;
  font-weight: 600;
}

.attachment-empty span:last-child {
  display: block;
  margin-top: 2px;
  color: var(--th-muted);
  font-size: 10.5px;
  line-height: 1.5;
}

.attachment-list {
  display: flex;
  flex-direction: column;
  gap: 7px;
  margin: 0;
  padding: 0;
  list-style: none;
}

.attachment-row {
  display: flex;
  min-width: 0;
  align-items: center;
  gap: 8px;
  padding: 8px 9px;
  border: 1px solid var(--th-line);
  border-radius: 7px;
  background: var(--th-panel);
}

.attachment-row__icon {
  display: grid;
  width: 28px;
  height: 28px;
  flex: 0 0 auto;
  place-items: center;
  border-radius: 6px;
  background: var(--th-sunken);
  color: var(--th-muted);
  font-size: 15px;
}

.attachment-row__main {
  display: flex;
  min-width: 0;
  flex: 1;
  flex-direction: column;
  color: var(--th-ink-soft);
  font-size: 11.5px;
  line-height: 1.45;
  text-decoration: none;
}

.attachment-row__main > span {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.attachment-row__main:hover > span {
  color: rgb(var(--primary-color));
  text-decoration: underline;
}

.attachment-row__main small {
  margin-top: 1px;
  color: var(--th-muted);
  font-size: 10px;
  font-variant-numeric: tabular-nums;
}

.attachment-row__delete {
  flex: 0 0 auto;
}

.attachment-body {
  min-height: 0;
  flex: 1 1 auto;
  overflow-y: auto;
  padding: 10px 16px 12px;
  scrollbar-color: var(--th-line-strong) transparent;
  scrollbar-width: thin;
}

.attachment-body::-webkit-scrollbar {
  width: 6px;
}

.attachment-body::-webkit-scrollbar-thumb {
  border-radius: 999px;
  background: var(--th-line-strong);
}
</style>
