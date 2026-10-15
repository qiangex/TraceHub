<script setup lang="ts">
import { NButton, NUpload } from 'naive-ui'
import type { UploadCustomRequestOptions } from 'naive-ui'
import { Paperclip, Upload } from 'lucide-vue-next'

import { deleteAttachment, uploadAttachment } from '@/service/api'
import type { Attachment } from '@/typings/api'
import { confirmDialog, message } from '@/utils/feedback'

/** 附件面板：上传走自定义请求（带登录态），删除前确认。 */
const props = defineProps<{ itemId: number; attachments: Attachment[] }>()
const emit = defineEmits<{ changed: [] }>()

async function uploadFile(options: UploadCustomRequestOptions) {
  const raw = options.file.file
  if (!raw) return

  await uploadAttachment(props.itemId, raw)
  message()?.success('已上传')
  emit('changed')
}

async function removeAttachment(id: number) {
  const ok = await confirmDialog({ title: '删除附件', content: '确定删除这个附件？', positiveText: '删除', danger: true })
  if (!ok) return

  await deleteAttachment(id)
  message()?.success('已删除')
  emit('changed')
}

function sizeInKb(size: number) {
  return `${Math.max(1, Math.round(size / 1024))} KB`
}
</script>

<template>
  <section class="card-pad">
    <div class="mb-3 flex items-center justify-between gap-3">
      <h3 class="m-0 shrink-0 text-sm font-semibold whitespace-nowrap text-ink">附件</h3>
      <NUpload class="shrink-0" style="width: auto" :show-file-list="false" :custom-request="uploadFile">
        <NButton size="small">
          <template #icon><Upload :size="14" /></template>
          上传
        </NButton>
      </NUpload>
    </div>

    <p v-if="!attachments.length" class="m-0 text-[13px] text-muted">暂无附件</p>
    <ul v-else class="m-0 list-none p-0 text-[13px]">
      <li v-for="file in attachments" :key="file.id" class="flex items-center gap-1.5 py-1.5">
        <Paperclip :size="14" class="shrink-0 text-muted" />
        <a class="truncate" :href="file.url" target="_blank">{{ file.filename }}</a>
        <span class="shrink-0 text-xs text-muted tabular">{{ sizeInKb(file.size) }}</span>
        <NButton size="tiny" quaternary type="error" class="ml-auto shrink-0" @click="removeAttachment(file.id)">
          删除
        </NButton>
      </li>
    </ul>
  </section>
</template>
