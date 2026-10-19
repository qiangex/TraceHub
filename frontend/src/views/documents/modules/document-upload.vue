<script setup lang="ts">
import type { UploadCustomRequestOptions } from 'naive-ui';
import { useLoading } from '@sa/hooks';
import { parseDocument } from '@/service/api';

defineOptions({
  name: 'DocumentUpload'
});

const props = defineProps<{
  mode: Api.Document.Mode;
  projectId: number | null;
}>();

const emit = defineEmits<{
  parsed: [result: Api.Document.ParseResult];
}>();

const { loading, startLoading, endLoading } = useLoading();

async function handleUpload(options: UploadCustomRequestOptions) {
  const raw = options.file.file;

  if (!raw) return;

  startLoading();
  try {
    const { data, error } = await parseDocument(raw, { projectId: props.projectId, mode: props.mode });

    if (error || !data) return;

    options.onFinish();
    emit('parsed', data);
  } finally {
    endLoading();
  }
}
</script>

<template>
  <section class="card" :class="{ 'opacity-70': loading }">
    <NUpload multiple :show-file-list="false" :custom-request="handleUpload" accept=".md,.markdown,.txt,.docx,.xlsx">
      <NUploadDragger>
        <div class="flex flex-col items-center gap-8px py-32px">
          <SvgIcon icon="mdi:file-document-arrow-right-outline" class="text-36px text-primary" />
          <p class="m-0 text-14px font-600 text-ink">点这里选择文件，或把文件拖进来</p>
          <p class="m-0 text-12px text-muted">支持 Markdown / 纯文本 / Word(.docx) / Excel(.xlsx)</p>
        </div>
      </NUploadDragger>
    </NUpload>

    <ul class="mt-16px mb-0 list-none p-0 text-12px leading-relaxed text-muted">
      <li>· `.doc` / `.xls` 是二进制老格式，读不出内容，请在 Office / WPS 里另存为 `.docx` / `.xlsx`。</li>
      <li>· 解析结果只是草稿，标了「需要确认」的行请逐条核对后再入库。</li>
      <li>· 文档里写明的日期会回填成记录的创建 / 完成时间，不会全挤在导入当天。</li>
    </ul>
  </section>
</template>

<style scoped></style>
