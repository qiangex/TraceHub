<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from 'vue';
import { downloadOpsAttachment, fetchOpsAttachmentPreview } from '@/service/api';
import { downloadBlob } from '@/utils/common';
import { formatOpsFileSize, isOpsPreviewType } from '@/utils/ops';

defineOptions({
  name: 'OpsUnitPreviewDialog'
});

/** 附件预览只处理后端允许内嵌的安全类型，其他格式一律引导下载。 */
const props = defineProps<{ attachment: Api.Ops.Attachment | null }>();
const visible = defineModel<boolean>('visible', { required: true });

const loading = ref(false);
const errorMessage = ref('');
const contentType = ref('');
const objectUrl = ref('');
const textContent = ref('');

const isImage = computed(() => contentType.value.startsWith('image/'));
const isPdf = computed(() => contentType.value === 'application/pdf');
const isMarkdown = computed(() => contentType.value === 'text/markdown');
const isText = computed(() => contentType.value === 'text/plain');

watch(visible, open => {
  if (open) {
    void load();
  } else {
    clearPreview();
  }
});

async function load() {
  const target = props.attachment;
  if (!target) return;
  if (!isOpsPreviewType(target.content_type)) {
    errorMessage.value = '该文件类型不支持在线预览，请下载查看。';
    return;
  }

  loading.value = true;
  errorMessage.value = '';
  clearPreview();
  try {
    const { data, error } = await fetchOpsAttachmentPreview(target.id);
    if (error || !data) {
      errorMessage.value = '附件预览加载失败，请稍后重试或下载查看。';
      return;
    }

    contentType.value = (target.content_type ?? '').split(';', 1)[0].trim().toLowerCase();
    if (contentType.value === 'text/plain' || contentType.value === 'text/markdown') {
      textContent.value = await data.text();
    } else {
      objectUrl.value = URL.createObjectURL(data);
    }
  } finally {
    loading.value = false;
  }
}

function clearPreview() {
  if (objectUrl.value) {
    URL.revokeObjectURL(objectUrl.value);
  }
  objectUrl.value = '';
  textContent.value = '';
  contentType.value = '';
  errorMessage.value = '';
}

async function download() {
  if (!props.attachment) return;
  const { blob, filename } = await downloadOpsAttachment(props.attachment.id);
  if (blob) downloadBlob(blob, filename ?? props.attachment.filename);
}

onBeforeUnmount(clearPreview);
</script>

<template>
  <NModal
    v-model:show="visible"
    preset="card"
    :title="props.attachment?.filename ?? '附件预览'"
    style="width: min(980px, calc(100vw - 40px)); max-height: calc(100vh - 40px)"
    content-scrollable
    @after-leave="clearPreview"
  >
    <div class="ops-preview">
      <div v-if="props.attachment" class="ops-preview__meta">
        <span>{{ props.attachment.content_type ?? '未知类型' }}</span>
        <span>{{ formatOpsFileSize(props.attachment.size) }}</span>
        <span class="font-mono">SHA-256 {{ props.attachment.sha256.slice(0, 16) }}…</span>
      </div>

      <NSpin :show="loading">
        <div class="ops-preview__stage">
          <NEmpty v-if="errorMessage" :description="errorMessage">
            <template #extra>
              <NButton size="small" :disabled="!props.attachment" @click="download">下载附件</NButton>
            </template>
          </NEmpty>
          <img
            v-else-if="isImage && objectUrl"
            class="ops-preview__image"
            :src="objectUrl"
            :alt="props.attachment?.filename ?? '附件图片'"
          />
          <iframe
            v-else-if="isPdf && objectUrl"
            class="ops-preview__pdf"
            :src="objectUrl"
            :title="props.attachment?.filename ?? 'PDF 预览'"
          />
          <MarkdownBlock v-else-if="isMarkdown" :source="textContent" />
          <pre v-else-if="isText" class="ops-preview__text">{{ textContent }}</pre>
          <div v-else-if="!loading && !errorMessage" class="ops-preview__placeholder">
            <SvgIcon icon="mdi:file-eye-outline" />
            <span>正在准备预览</span>
          </div>
        </div>
      </NSpin>
    </div>

    <template #footer>
      <div class="flex justify-end gap-8px">
        <NButton @click="visible = false">关闭</NButton>
        <NButton type="primary" :disabled="!props.attachment" @click="download">
          <template #icon><SvgIcon icon="mdi:download-outline" /></template>
          下载
        </NButton>
      </div>
    </template>
  </NModal>
</template>
