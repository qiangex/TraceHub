<script setup lang="ts">
import { computed, onBeforeUnmount, reactive, ref, watch } from 'vue';
import { fetchPendingLibraryUploads, resolveLibraryUpload } from '@/service/api';
import { LIBRARY_CATEGORIES } from '@/constants/library';
import { formatElapsed } from '@/utils/common';

defineOptions({ name: 'DocumentPendingUploadDrawer' });

const visible = defineModel<boolean>('visible', { required: true });
const emit = defineEmits<{ changed: [] }>();

const uploads = ref<Api.Library.UploadDraft[]>([]);
const loading = ref(false);
const busy = reactive<Record<number, boolean>>({});
const titles = reactive<Record<number, string>>({});
const REFRESH_INTERVAL_MS = 3000;
let refreshTimer: ReturnType<typeof setTimeout> | undefined;

const pendingCount = computed(() => uploads.value.length);
const hasProcessing = computed(() => uploads.value.some(upload => upload.status === 'processing'));

watch(visible, show => {
  if (show) {
    void load();
    return;
  }
  clearTimeout(refreshTimer);
});

async function load() {
  if (loading.value) return;
  clearTimeout(refreshTimer);
  const wasProcessing = hasProcessing.value;
  let requestFailed = false;
  loading.value = true;
  try {
    const { data, error } = await fetchPendingLibraryUploads();
    if (error) {
      requestFailed = true;
      return;
    }
    uploads.value = data ?? [];
    uploads.value.forEach(upload => {
      if (titles[upload.id] === undefined) titles[upload.id] = upload.title;
    });
  } finally {
    loading.value = false;
    if (wasProcessing && !hasProcessing.value) emit('changed');
    if (!requestFailed && visible.value && hasProcessing.value) {
      refreshTimer = setTimeout(() => void load(), REFRESH_INTERVAL_MS);
    }
  }
}

function categoryLabel(value: string) {
  return LIBRARY_CATEGORIES.find(item => item.value === value)?.label ?? '其他';
}

function candidateName(upload: Api.Library.UploadDraft) {
  return upload.candidate_document?.title ?? '候选资料';
}

function scoreLabel(score?: number | null) {
  return score ? `${Math.round(score * 100)}%` : '完全相同';
}

async function resolve(upload: Api.Library.UploadDraft, action: 'merge' | 'new_document' | 'ignore') {
  if (busy[upload.id]) return;
  busy[upload.id] = true;
  try {
    const { error } = await resolveLibraryUpload(upload.id, {
      action,
      document_id: action === 'merge' ? upload.candidate_document_id : undefined,
      title: action === 'new_document' ? titles[upload.id]?.trim() : undefined
    });
    if (error) return;

    window.$message?.success(
      action === 'merge'
        ? `已归入「${candidateName(upload)}」`
        : action === 'new_document'
          ? '已作为独立资料归档'
          : '已忽略这份上传'
    );
    await load();
    emit('changed');
  } finally {
    busy[upload.id] = false;
  }
}

onBeforeUnmount(() => clearTimeout(refreshTimer));
</script>

<template>
  <NDrawer v-model:show="visible" width="min(720px, 100vw)" placement="right">
    <NDrawerContent title="处理队列" closable>
      <template #header>
        <div class="flex items-center gap-8px">
          <span class="text-15px font-600 text-ink">待处理上传</span>
          <NTag size="small" :bordered="false">{{ pendingCount }}</NTag>
          <span v-if="hasProcessing" class="inline-flex items-center gap-4px text-11px text-primary">
            <NSpin :size="12" />
            自动刷新中
          </span>
        </div>
      </template>

      <div class="flex min-h-full flex-col gap-12px">
        <NAlert type="info" :bordered="false">
          <span class="block text-12px leading-relaxed">
            转换、OCR、索引和相似版本判断都在后台进行。只有中置信度候选和完全重复文件需要人工确认。
          </span>
        </NAlert>

        <div v-if="loading" class="grid min-h-180px place-items-center">
          <NSpin size="small" />
        </div>

        <div v-else-if="!uploads.length" class="grid min-h-220px place-items-center text-center">
          <div class="flex flex-col items-center gap-8px">
            <SvgIcon icon="mdi:inbox-outline" class="text-30px text-muted" />
            <p class="m-0 text-13px font-550 text-ink">处理队列已清空</p>
            <span class="text-11px text-muted">新上传的资料会自动出现在这里。</span>
          </div>
        </div>

        <template v-else>
          <article
            v-for="upload in uploads"
            :key="upload.id"
            class="overflow-hidden rd-10px border border-line bg-panel"
          >
            <div class="flex items-start gap-10px px-14px py-12px">
              <span class="grid h-34px w-34px shrink-0 place-items-center rd-9px bg-sunken text-18px text-muted">
                <SvgIcon
                  :icon="upload.status === 'processing' ? 'mdi:loading' : 'mdi:file-alert-outline'"
                  :class="upload.status === 'processing' ? 'animate-spin' : ''"
                />
              </span>
              <div class="min-w-0 flex-1">
                <div class="flex flex-wrap items-center gap-7px">
                  <strong class="truncate text-13px font-550 text-ink" :title="upload.filename">
                    {{ upload.filename }}
                  </strong>
                  <NTag
                    size="tiny"
                    :type="upload.status === 'processing' ? 'info' : 'warning'"
                    :bordered="false"
                  >
                    {{ upload.display_status }}
                  </NTag>
                  <span class="text-10px text-muted">{{ categoryLabel(upload.category) }}</span>
                </div>
                <p class="mt-4px mb-0 text-11px text-muted">
                  {{ upload.project?.name ?? '未归类项目' }} · {{ upload.uploader?.display_name ?? '未知上传人' }}
                  · 进入队列 {{ formatElapsed(upload.created_at) }}
                </p>
                <p v-if="upload.error" class="mt-4px mb-0 text-11px text-warn">{{ upload.error }}</p>
              </div>
            </div>

            <div
              v-if="upload.status === 'needs_confirmation' || upload.status === 'duplicate'"
              class="border-t border-line bg-sunken px-14px py-11px"
            >
              <p class="m-0 text-11px leading-relaxed text-ink-soft">
                疑似已有资料
                <strong class="text-warn">「{{ candidateName(upload) }}」</strong>
                ，匹配度 {{ scoreLabel(upload.match_score) }}。
              </p>
              <div class="mt-9px flex flex-wrap items-center gap-8px">
                <NInput v-model:value="titles[upload.id]" size="tiny" class="min-w-220px flex-1" placeholder="新资料标题" />
                <NButton
                  v-if="upload.status === 'needs_confirmation'"
                  size="tiny"
                  type="primary"
                  :loading="busy[upload.id]"
                  @click="resolve(upload, 'merge')"
                >
                  归为已有资料的新版本
                </NButton>
                <NButton size="tiny" :loading="busy[upload.id]" @click="resolve(upload, 'new_document')">
                  作为新资料
                </NButton>
                <NButton size="tiny" quaternary :loading="busy[upload.id]" @click="resolve(upload, 'ignore')">
                  忽略
                </NButton>
              </div>
            </div>
          </article>
        </template>

        <div
          v-if="hasProcessing"
          class="rounded-8px border border-dashed border-line px-12px py-10px text-11px text-muted"
        >
          有文件仍在转换或 OCR，列表会自动刷新。也可以关闭窗口，后台完成时会同步更新资料库。
        </div>
      </div>

      <template #footer>
        <NButton :loading="loading" @click="load">
          <template #icon><SvgIcon icon="mdi:refresh" /></template>
          刷新状态
        </NButton>
      </template>
    </NDrawerContent>
  </NDrawer>
</template>

<style scoped>
:deep(.n-drawer-body) {
  background: var(--th-sunken);
}
</style>
