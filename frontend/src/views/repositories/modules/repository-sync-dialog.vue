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
      return "同步中";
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
  return state.value.message || (state.value.status === "success" ? "本次同步已完成。" : "任务已结束");
});
const secondaryMessage = computed(() => {
  const message = state.value?.message?.trim();
  return message && message !== progressText.value ? message : "";
});
const needsPassword = computed(
  () => Boolean(props.repository?.svn_username) && !props.repository?.has_svn_password,
);
const syncStats = computed(() => [
  { label: "总 revision", value: state.value?.total_revisions ?? 0 },
  { label: "已处理", value: state.value?.processed_revisions ?? 0 },
  { label: "导入", value: state.value?.imported ?? 0 },
  { label: "关联台账", value: state.value?.linked_items ?? 0 },
]);
const syncButtonLabel = computed(() => {
  if (isRunning.value) return "同步进行中";
  if (state.value?.status === "success") return "再次同步";
  if (state.value?.status === "failed") return "重新同步";
  return "开始同步";
});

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
    title: "确认同步仓库",
    content: `将从 r${props.repository.last_synced_revision} 之后连续同步到「${props.repository.name}」当前 HEAD，并回写带 TH 编号的台账时间线。是否开始？`,
    positiveText: "开始同步",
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
    :title="repository ? `同步仓库 · ${repository.name}` : '同步仓库'"
    style="width: min(520px, calc(100vw - 32px)); max-height: calc(100vh - 32px)"
  >
    <div v-if="repository" class="flex flex-col gap-14px">
      <div class="rd-8px border border-line bg-sunken px-12px py-10px text-12px text-muted">
        <p class="m-0 break-all">{{ repository.svn_url || "未配置 SVN 地址" }}</p>
        <div class="mt-4px flex flex-wrap gap-x-12px gap-y-2px">
          <span>账号：{{ repository.svn_username || "匿名访问" }}</span>
          <span>当前 r{{ repository.last_synced_revision }}</span>
          <span>{{ repository.has_svn_password ? "密码已保存" : "未保存密码" }}</span>
        </div>
      </div>

      <NAlert v-if="needsPassword" type="warning" :bordered="false">
        这个仓库尚未保存 SVN 密码。请先编辑仓库填写密码；如果使用 SSH 密钥或匿名访问，可以忽略。
      </NAlert>

      <section class="rd-8px border border-line px-14px py-12px" aria-live="polite">
        <div class="mb-10px flex items-center justify-between gap-12px">
          <span class="text-12px text-muted">同步状态</span>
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
        <p v-if="secondaryMessage" class="mb-0 mt-4px break-words text-12px text-ink-soft">
          {{ secondaryMessage }}
        </p>
        <div class="mt-10px grid grid-cols-4 gap-8px max-sm:grid-cols-2">
          <div
            v-for="stat in syncStats"
            :key="stat.label"
            class="rd-7px border border-line bg-sunken px-9px py-7px"
          >
            <span class="block text-10px text-muted">{{ stat.label }}</span>
            <strong class="mt-1px block font-mono text-14px font-600 text-ink">
              {{ stat.value }}
            </strong>
          </div>
        </div>
      </section>

      <NAlert v-if="state?.status === 'failed'" type="error" :bordered="false">
        {{ state.error || "同步失败" }}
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
          {{ syncButtonLabel }}
        </NButton>
      </div>
    </template>
  </NModal>
</template>

<style scoped></style>
