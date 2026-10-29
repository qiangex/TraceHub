<script setup lang="ts">
import { computed, ref } from 'vue';
import type { UploadCustomRequestOptions } from 'naive-ui';
import { useLoading } from '@sa/hooks';
import { parseDocument } from '@/service/api';

defineOptions({
  name: 'DocumentUpload'
});

const props = defineProps<{
  mode: Api.Document.Mode;
  projectId: number | null;
  maxUploadMb: number | null;
  supportedExtensions: string[];
  legacyExtensions: Record<string, string>;
}>();

const emit = defineEmits<{
  parsed: [result: Api.Document.ParseResult];
}>();

const { loading, startLoading, endLoading } = useLoading();
const selectedName = ref('');

const supportedSet = computed(() => new Set(props.supportedExtensions.map(extension => extension.toLowerCase())));
const accept = computed(() => {
  const extensions = [...props.supportedExtensions, ...Object.keys(props.legacyExtensions)];

  return extensions.length ? extensions.join(',') : '.md,.markdown,.txt,.docx,.xlsx';
});
const extensionLabel = computed(() => props.supportedExtensions.join(' / ') || '.md / .txt / .docx / .xlsx');
const legacyHint = computed(() =>
  Object.entries(props.legacyExtensions)
    .map(([oldExtension, newExtension]) => `${oldExtension} 另存为 ${newExtension}`)
    .join('，')
);

async function handleUpload(options: UploadCustomRequestOptions) {
  const raw = options.file.file;

  if (!raw || loading.value) {
    options.onError();
    return;
  }

  const suffix = `.${raw.name.split('.').pop()?.toLowerCase() ?? ''}`;

  // 能力接口还没返回时先交给后端判格式，避免页面刚打开就误拒正常文件
  if (supportedSet.value.size && !supportedSet.value.has(suffix)) {
    const replacement = props.legacyExtensions[suffix];
    window.$message?.warning(
      replacement ? `${suffix} 是旧格式，请先在 Office / WPS 里另存为 ${replacement}` : `暂不支持 ${suffix} 文件`
    );
    options.onError();
    return;
  }

  if (props.maxUploadMb && raw.size > props.maxUploadMb * 1024 * 1024) {
    window.$message?.warning(`文件超过 ${props.maxUploadMb}MB，请拆分后再导入`);
    options.onError();
    return;
  }

  selectedName.value = raw.name;
  startLoading();
  options.onProgress({ percent: 10 });
  try {
    const { data, error } = await parseDocument(raw, { projectId: props.projectId, mode: props.mode });

    if (error || !data) {
      selectedName.value = '';
      options.onError();
      return;
    }

    options.onProgress({ percent: 100 });
    options.onFinish();
    emit('parsed', data);
  } finally {
    endLoading();
  }
}
</script>

<template>
  <section class="card relative min-w-0 overflow-hidden">
    <header class="relative overflow-hidden border-b border-line bg-sunken px-22px py-20px max-sm:px-16px">
      <div
        class="pointer-events-none absolute -right-80px -top-100px h-240px w-240px rd-full bg-primary/10 blur-3xl"
      />
      <div class="relative flex items-start gap-14px">
        <span class="grid h-44px w-44px shrink-0 place-items-center rd-13px bg-primary text-23px text-white shadow-sm">
          <SvgIcon icon="mdi:file-document-arrow-right-outline" />
        </span>
        <div class="min-w-0">
          <h2 class="m-0 text-17px font-600 text-ink">把文档变成可核对的记录草稿</h2>
          <p class="mt-5px mb-0 max-w-620px text-12px leading-relaxed text-muted">
            一次上传一份文件。系统结合规则事实线索与语义理解判断记录边界，确认无误后才会写入记录台账。
          </p>
          <div class="mt-10px flex flex-wrap items-center gap-6px text-11px text-muted">
            <span class="rd-full border border-line bg-panel px-8px py-3px">{{ extensionLabel }}</span>
            <span v-if="maxUploadMb" class="rd-full border border-line bg-panel px-8px py-3px">
              单文件最大 {{ maxUploadMb }}MB
            </span>
            <span class="rd-full border border-line bg-panel px-8px py-3px">仅解析草稿，不会直接入库</span>
          </div>
        </div>
      </div>
    </header>

    <div class="relative p-18px max-sm:p-12px">
      <NUpload
        :multiple="false"
        :disabled="loading"
        :show-file-list="false"
        :custom-request="handleUpload"
        :accept="accept"
      >
        <NUploadDragger class="transition-colors hover:border-primary">
          <div class="flex flex-col items-center gap-8px px-16px py-32px max-sm:py-26px">
            <span class="grid h-52px w-52px place-items-center rd-16px bg-primary-soft text-27px text-primary">
              <SvgIcon :icon="loading ? 'mdi:loading' : 'mdi:cloud-upload-outline'" :class="{ 'animate-spin': loading }" />
            </span>
            <p class="m-0 text-14px font-600 text-ink">
              {{ loading ? '正在解析文档，请稍候' : '点击选择文件，或直接拖到这里' }}
            </p>
            <p class="m-0 text-center text-12px leading-relaxed text-muted">
              {{
                loading
                  ? '复杂文档交给大模型时可能需要多等几秒，请不要关闭页面。'
                  : '支持 Markdown、纯文本、Word 和 Excel；表格请保留表头行。'
              }}
            </p>
          </div>
        </NUploadDragger>
      </NUpload>

      <div v-if="loading" class="pointer-events-none absolute inset-x-18px inset-y-18px grid place-items-center rd-10px bg-panel/75">
        <div class="flex flex-col items-center gap-10px rd-12px border border-line bg-panel px-24px py-18px shadow-sm">
          <NSpin size="small" />
          <p class="m-0 max-w-360px truncate text-12px font-500 text-ink">{{ selectedName }}</p>
          <p class="m-0 text-11px text-muted">正在理解文档并生成可编辑草稿</p>
        </div>
      </div>

      <div class="mt-14px grid gap-10px sm:grid-cols-3">
        <div class="rd-8px border border-line bg-sunken px-12px py-11px">
          <div class="flex items-center gap-7px text-12px font-500 text-ink">
            <SvgIcon icon="mdi:format-list-checks" class="text-15px text-primary" />
            先看清再入库
          </div>
          <p class="mt-5px mb-0 text-11px leading-relaxed text-muted">预览里可改标题、类型、状态、日期和人天，再统一提交。</p>
        </div>
        <div class="rd-8px border border-line bg-sunken px-12px py-11px">
          <div class="flex items-center gap-7px text-12px font-500 text-ink">
            <SvgIcon icon="mdi:calendar-check-outline" class="text-15px text-primary" />
            保留文档日期
          </div>
          <p class="mt-5px mb-0 text-11px leading-relaxed text-muted">文档里的创建、完成和报工日期会回填，不会全挤到导入当天。</p>
        </div>
        <div class="rd-8px border border-line bg-sunken px-12px py-11px">
          <div class="flex items-center gap-7px text-12px font-500 text-ink">
            <SvgIcon icon="mdi:file-alert-outline" class="text-15px text-warn" />
            旧格式先另存
          </div>
          <p class="mt-5px mb-0 text-11px leading-relaxed text-muted">
            {{ legacyHint || '.doc / .xls 请先另存为 .docx / .xlsx' }}
          </p>
        </div>
      </div>
    </div>
  </section>
</template>

<style scoped></style>
