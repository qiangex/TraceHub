<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from "vue";
import { useLoading } from "@sa/hooks";
import { fetchRepositorySyncState, startRepositorySync } from "@/service/api";

defineOptions({
  name: "RepositorySyncDialog",
});

const props = defineProps<{ repository?: Api.CodeRepository.Repository | null }>();
const emit = defineEmits<{ pulled: [] }>();
const visible = defineModel<boolean>("visible", { required: true });
const { loading, startLoading, endLoading } = useLoading();
const state = ref<Api.CodeRepository.SyncState | null>(null);

let pollTimer: number | undefined;

const isRunning = computed(() => state.value?.status === "running");
const canStart = computed(
  () => Boolean(props.repository?.is_active && props.repository.svn_url) && !isRunning.value,
);
const progress = computed(() => {
  if (state.value?.status === "success") return 100;
  const total = state.value?.total_revisions ?? 0;
  const processed = state.value?.processed_revisions ?? 0;
  return total > 0 ? Math.min(100, Math.round((processed / total) * 100)) : 0;
});
const progressStatus = computed<"default" | "success" | "error">(() => {
  if (state.value?.status === "success") return "success";
  if (state.value?.status === "failed") return "error";
  return "default";
});
const statusLabel = computed(() => {
  switch (state.value?.status) {
    case "running":
      return "拉取中";
    case "success":
      return "已完成";
    case "failed":
      return "失败";
    default:
      return "等待开始";
  }
});
const statusType = computed<"default" | "info" | "success" | "error">(() => {
  switch (state.value?.status) {
    case "running":
      return "info";
    case "success":
      return "success";
    case "failed":
      return "error";
    default:
      return "default";
  }
});
const progressText = computed(() => {
  if (!state.value) return "正在读取任务状态...";
  if (state.value.status === "idle") {
    return `从 r${state.value.last_synced_revision + 1} 开始，拉取到 SVN 当前 HEAD`;
  }
  if (state.value.status === "running" && state.value.total_revisions === 0) {
    return "正在连接 SVN，读取 HEAD revision...";
  }
  if (state.value.total_revisions > 0) {
    return `已处理 ${state.value.processed_revisions} / ${state.value.total_revisions} 条，当前 r${state.value.last_synced_revision}，目标 r${state.value.target_revision}`;
  }
  return state.value.message || "任务已结束";
});
const needsPassword = computed(
  () => Boolean(props.repository?.svn_username) && !props.repository?.has_svn_password,
);

function stopPolling() {
  if (pollTimer !== undefined) {
    window.clearTimeout(pollTimer);
    pollTimer = undefined;
  }
}

function schedulePolling() {
  stopPolling();
  if (!visible.value) return;
  pollTimer = window.setTimeout(() => {
    void loadStatus();
  }, 1000);
}

async function loadStatus() {
  if (!props.repository || !visible.value) return;
  const { data, error } = await fetchRepositorySyncState(props.repository.id);
  if (error || !data) {
    stopPolling();
    return;
  }

  const wasRunning = state.value?.status === "running";
  state.value = data;
  if (data.status === "running") {
    schedulePolling();
  } else {
    stopPolling();
    if (wasRunning) emit("pulled");
  }
}

function submit() {
  if (!props.repository || !canStart.value) return;
  window.$dialog?.warning({
    title: "确认拉取全部提交",
    content: `将从 r${props.repository.last_synced_revision} 之后连续拉取到「${props.repository.name}」当前 HEAD，并回写带 TH 编号的台账时间线。是否开始？`,
    positiveText: "开始拉取",
    negativeText: "取消",
    onPositiveClick: pull,
  });
}

async function pull() {
  if (!props.repository) return;
  startLoading();
  try {
    const { data, error } = await startRepositorySync(props.repository.id);
    if (error || !data) {
      await loadStatus();
      return;
    }
    state.value = data;
    schedulePolling();
  } finally {
    endLoading();
  }
}

watch(visible, (open) => {
  stopPolling();
  if (!open) return;
  state.value = null;
  void loadStatus();
});

watch(
  () => props.repository?.id,
  () => {
    if (!visible.value) return;
    state.value = null;
    void loadStatus();
  },
);

onBeforeUnmount(stopPolling);
</script>

<template>
  <NModal
    v-model:show="visible"
    preset="card"
    :title="repository ? `拉取提交 · ${repository.name}` : '拉取提交'"
    style="width: min(520px, calc(100vw - 32px)); max-height: calc(100vh - 32px)"
  >
    <div v-if="repository" class="flex flex-col gap-14px">
      <div class="rd-10px border border-line bg-sunken px-12px py-10px text-12px text-muted">
        <p class="m-0 break-all">{{ repository.svn_url || "未配置 SVN 地址" }}</p>
        <p class="m-0 mt-4px">保存的账号：{{ repository.svn_username || "匿名访问" }}</p>
      </div>

      <NAlert v-if="needsPassword" type="warning" :bordered="false">
        这个仓库尚未保存 SVN 密码。请先编辑仓库填写密码；如果使用 SSH 密钥或匿名访问，可以忽略。
      </NAlert>

      <section class="rd-10px border border-line px-14px py-12px" aria-live="polite">
        <div class="mb-10px flex items-center justify-between gap-12px">
          <span class="text-12px text-muted">拉取状态</span>
          <NTag :type="statusType" size="small" :bordered="false">{{ statusLabel }}</NTag>
        </div>
        <NProgress
          type="line"
          :percentage="progress"
          :status="progressStatus"
          :processing="isRunning"
          :show-indicator="false"
          :height="10"
        />
        <p class="mb-0 mt-8px break-words text-12px text-muted">{{ progressText }}</p>
        <p v-if="state?.message" class="mb-0 mt-4px break-words text-12px text-ink-soft">
          {{ state.message }}
        </p>
        <div
          v-if="state && (state.imported || state.duplicates || state.linked_items)"
          class="mt-8px flex flex-wrap gap-8px text-11px text-muted"
        >
          <span>导入 {{ state.imported }}</span>
          <span>跳过 {{ state.duplicates }}</span>
          <span>关联台账 {{ state.linked_items }}</span>
        </div>
      </section>

      <NAlert v-if="state?.status === 'failed'" type="error" :bordered="false">
        {{ state.error || "拉取失败" }}
      </NAlert>

      <p v-if="isRunning" class="m-0 text-12px text-muted">
        关闭弹窗不会中断任务，稍后可以重新打开查看进度。
      </p>
    </div>

    <template #footer>
      <div class="flex justify-end gap-8px">
        <NButton @click="visible = false">{{ isRunning ? "关闭" : "取消" }}</NButton>
        <NButton type="primary" :loading="loading" :disabled="!canStart" @click="submit">
          <template #icon><SvgIcon icon="mdi:cloud-download-outline" /></template>
          {{ isRunning ? "拉取中" : "开始拉取" }}
        </NButton>
      </div>
    </template>
  </NModal>
</template>

<style scoped></style>
