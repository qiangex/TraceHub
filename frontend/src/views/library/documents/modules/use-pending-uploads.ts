import { computed, ref, watch } from 'vue';
import { useDocumentVisibility, useEventListener, useIntervalFn } from '@vueuse/core';
import { fetchPendingLibraryUploads } from '@/service/api';

interface PendingUploadOptions {
  isEnabled: () => boolean;
  reloadDocuments: () => Promise<void>;
  clearSelection: () => void;
}

const MIN_REFRESH_GAP_MS = 20 * 1000;
const REFRESH_INTERVAL_MS = 60 * 1000;

/** 资料列表页的待处理上传队列：数量、轮询和回焦刷新。 */
export function usePendingUploads(options: PendingUploadOptions) {
  const pendingCount = ref(0);
  const pendingLoading = ref(false);
  const documentVisibility = useDocumentVisibility();
  let lastLoadedAt = 0;

  const activePendingText = computed(() =>
    pendingCount.value ? `待处理 ${pendingCount.value}` : '处理队列已清空'
  );

  async function loadPendingCount(loadOptions: { reloadOnDecrease?: boolean } = {}) {
    if (pendingLoading.value) return;

    const { reloadOnDecrease = true } = loadOptions;
    const previousCount = pendingCount.value;
    pendingLoading.value = true;
    try {
      const { data: uploads, error } = await fetchPendingLibraryUploads();
      if (error) return;

      const nextCount = uploads?.length ?? 0;
      pendingCount.value = nextCount;
      lastLoadedAt = Date.now();

      // 有上传从队列消失，说明已经归档或失败，列表需要同步最新资料。
      if (reloadOnDecrease && options.isEnabled() && nextCount < previousCount) {
        options.clearSelection();
        await options.reloadDocuments();
      }
    } finally {
      pendingLoading.value = false;
    }
  }

  function refreshPendingIfStale() {
    if (!options.isEnabled() || pendingLoading.value) return;
    if (Date.now() - lastLoadedAt < MIN_REFRESH_GAP_MS) return;
    void loadPendingCount();
  }

  useEventListener(window, 'focus', refreshPendingIfStale);
  watch(documentVisibility, value => {
    if (value === 'visible') refreshPendingIfStale();
  });
  useIntervalFn(() => {
    if (documentVisibility.value === 'visible' && pendingCount.value > 0) {
      void loadPendingCount();
    }
  }, REFRESH_INTERVAL_MS);

  return {
    pendingCount,
    activePendingText,
    loadPendingCount
  };
}
