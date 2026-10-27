<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from "vue";
import { fetchRepositorySyncState, startRepositorySync } from "@/service/api";

defineOptions({
  name: "RepositoryBatchSyncDialog",
});

type BatchRowStatus = "idle" | "starting" | "running" | "success" | "failed";

interface BatchRow {
  repository: Api.CodeRepository.Repository;
  status: BatchRowStatus;
  targetRevision: number;
  totalRevisions: number;
  processedRevisions: number;
  imported: number;
  duplicates: number;
  linkedItems: number;
  lastSyncedRevision: number;
  message?: string | null;
  error?: string | null;
}

const props = defineProps<{ repositories: Api.CodeRepository.Repository[] }>();
const emit = defineEmits<{ started: []; finished: [] }>();
const visible = defineModel<boolean>("visible", { required: true });
const rows = ref<BatchRow[]>([]);
const starting = ref(false);

let pollTimer: number | undefined;
let finishedNotified = false;

const isAnyRunning = computed(() =>
  rows.value.some(row => row.status === "running" || row.status === "starting"),
);
const finishedCount = computed(
  () => rows.value.filter(row => row.status === "success" || row.status === "failed").length,
);
const failedCount = computed(() => rows.value.filter(row => row.status === "failed").length);
const canStart = computed(
  () =>
    Boolean(rows.value.length) &&
    !starting.value &&
    rows.value.some(row => row.status !== "running" && row.status !== "starting"),
);
const totalRevisions = computed(() =>
  rows.value.reduce((total, row) => total + row.totalRevisions, 0),
);
const processedRevisions = computed(() =>
  rows.value.reduce((total, row) => total + row.processedRevisions, 0),
);
const allFinished = computed(
  () =>
    Boolean(rows.value.length) &&
    rows.value.every(row => row.status === "success" || row.status === "failed"),
);
const progress = computed(() => {
  if (allFinished.value) return 100;
  if (!totalRevisions.value) return 0;
  return Math.min(100, Math.round((processedRevisions.value / totalRevisions.value) * 100));
});
const progressStatus = computed<"default" | "success" | "error">(() => {
  if (isAnyRunning.value) return "default";
  if (!allFinished.value) return "default";
  return failedCount.value ? "error" : "success";
});
const targetKey = computed(() => props.repositories.map(repository => repository.id).join(","));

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
    void loadStatuses();
  }, 1000);
}

function initializeRows() {
  rows.value = props.repositories.map(repository => {
    const running = repository.sync_status === "running";

    return {
      repository,
      status: running ? "running" : "idle",
      targetRevision: running ? repository.sync_target_revision : 0,
      totalRevisions: running ? repository.sync_total_revisions : 0,
      processedRevisions: running ? repository.sync_processed_revisions : 0,
      imported: running ? repository.sync_imported : 0,
      duplicates: running ? repository.sync_duplicates : 0,
      linkedItems: running ? repository.sync_linked_items : 0,
      lastSyncedRevision: repository.last_synced_revision,
      message: running ? repository.sync_message : null,
      error: null,
    };
  });
  finishedNotified = false;

  if (isAnyRunning.value) {
    schedulePolling();
  }
}

function applyState(row: BatchRow, state: Api.CodeRepository.SyncState) {
  row.status = state.status;
  row.targetRevision = state.target_revision;
  row.totalRevisions = state.total_revisions;
  row.processedRevisions = state.processed_revisions;
  row.imported = state.imported;
  row.duplicates = state.duplicates;
  row.linkedItems = state.linked_items;
  row.lastSyncedRevision = state.last_synced_revision;
  row.message = state.message;
  row.error = state.error;
}

async function startBatch() {
  if (!canStart.value) return;

  starting.value = true;
  finishedNotified = false;
  try {
    for (const row of rows.value) {
      if (row.status === "running") continue;

      if (!row.repository.is_active) {
        row.status = "failed";
        row.error = "仓库已停用，未启动同步";
        row.message = row.error;
        continue;
      }
      if (!row.repository.svn_url) {
        row.status = "failed";
        row.error = "仓库未配置 SVN 地址";
        row.message = row.error;
        continue;
      }

      row.status = "starting";
      row.error = null;
      row.message = "正在启动后台拉取任务...";
      const { data, error } = await startRepositorySync(row.repository.id);
      if (error || !data) {
        row.status = "failed";
        row.error = "拉取任务启动失败，请查看错误提示";
        row.message = row.error;
        continue;
      }
      applyState(row, data);
    }
  } finally {
    starting.value = false;
  }

  emit("started");
  if (isAnyRunning.value) {
    schedulePolling();
  } else {
    notifyFinished();
  }
}

async function loadStatuses() {
  const runningRows = rows.value.filter(
    row => row.status === "running" || row.status === "starting",
  );
  if (!runningRows.length) {
    notifyFinished();
    return;
  }

  await Promise.all(
    runningRows.map(async row => {
      const { data, error } = await fetchRepositorySyncState(row.repository.id);
      if (!error && data) applyState(row, data);
    }),
  );

  if (isAnyRunning.value) {
    schedulePolling();
  } else {
    notifyFinished();
  }
}

function notifyFinished() {
  if (finishedNotified || !allFinished.value) return;
  finishedNotified = true;
  emit("finished");
}

function statusLabel(status: BatchRowStatus) {
  switch (status) {
    case "starting":
      return "启动中";
    case "running":
      return "拉取中";
    case "success":
      return "已完成";
    case "failed":
      return "失败";
    default:
      return "待开始";
  }
}

function statusType(status: BatchRowStatus): "default" | "info" | "success" | "error" {
  switch (status) {
    case "starting":
    case "running":
      return "info";
    case "success":
      return "success";
    case "failed":
      return "error";
    default:
      return "default";
  }
}

function rowProgress(row: BatchRow) {
  if (row.status === "success" || row.status === "failed") return 100;
  if (row.status === "idle" || !row.totalRevisions) return 0;
  return Math.min(
    100,
    Math.round((row.processedRevisions / row.totalRevisions) * 100),
  );
}

function rowProgressStatus(row: BatchRow): "default" | "success" | "error" {
  if (row.status === "success") return "success";
  if (row.status === "failed") return "error";
  return "default";
}

watch(visible, open => {
  stopPolling();
  if (!open) return;

  if (!isAnyRunning.value) {
    initializeRows();
  } else {
    schedulePolling();
  }
});

watch(targetKey, () => {
  if (!visible.value || isAnyRunning.value) return;
  initializeRows();
});

onBeforeUnmount(stopPolling);
</script>

<template>
  <NModal
    v-model:show="visible"
    preset="card"
    content-scrollable
    title="批量同步 SVN 仓库"
    style="width: min(720px, calc(100vw - 32px)); max-height: calc(100vh - 32px)"
  >
    <div v-if="rows.length" class="flex flex-col gap-12px">
      <section class="rd-10px border border-line bg-sunken px-14px py-12px" aria-live="polite">
        <div class="mb-9px flex flex-wrap items-center justify-between gap-8px">
          <strong class="text-13px text-ink">
            {{ finishedCount }} / {{ rows.length }} 个仓库已结束
          </strong>
          <span class="text-11px text-muted">
            已处理 {{ processedRevisions }} / {{ totalRevisions }} 条 revision
          </span>
        </div>
        <NProgress
          type="line"
          :percentage="progress"
          :status="progressStatus"
          :processing="isAnyRunning"
          :show-indicator="false"
          :height="10"
        />
        <p class="mb-0 mt-8px text-12px text-muted">
          每个仓库会从各自的最后 revision 之后连续拉取到当前 HEAD。
        </p>
      </section>

      <div class="flex max-h-[52vh] flex-col gap-8px overflow-auto pr-2px">
        <article
          v-for="row in rows"
          :key="row.repository.id"
          class="rd-9px border border-line px-12px py-10px"
        >
          <div class="flex items-center justify-between gap-10px">
            <div class="min-w-0">
              <strong class="block truncate text-13px font-550 text-ink">
                {{ row.repository.name }}
              </strong>
              <span class="block truncate font-mono text-10px text-muted">
                {{ row.repository.svn_url || "未配置 SVN 地址" }}
              </span>
            </div>
            <NTag :type="statusType(row.status)" size="small" :bordered="false">
              {{ statusLabel(row.status) }}
            </NTag>
          </div>

          <NProgress
            class="mt-8px"
            type="line"
            :percentage="rowProgress(row)"
            :status="rowProgressStatus(row)"
            :processing="row.status === 'starting' || row.status === 'running'"
            :show-indicator="false"
            :height="6"
          />
          <div class="mt-6px flex flex-wrap items-center gap-x-10px gap-y-3px text-11px text-muted">
            <span>当前 r{{ row.lastSyncedRevision }}</span>
            <span v-if="row.totalRevisions">
              {{ row.processedRevisions }} / {{ row.totalRevisions }} 条
            </span>
            <span v-if="row.imported">导入 {{ row.imported }}</span>
            <span v-if="row.duplicates">跳过 {{ row.duplicates }}</span>
            <span v-if="row.linkedItems">关联台账 {{ row.linkedItems }}</span>
          </div>
          <p
            v-if="row.error || row.message"
            class="mb-0 mt-5px break-words text-11px"
            :class="row.error ? 'text-danger' : 'text-muted'"
          >
            {{ row.error || row.message }}
          </p>
        </article>
      </div>

      <p v-if="isAnyRunning" class="m-0 text-12px text-muted">
        关闭弹窗不会中断任务，重新打开可继续查看批量进度。
      </p>
    </div>

    <template #footer>
      <div class="flex justify-end gap-8px">
        <NButton @click="visible = false">{{ isAnyRunning ? "关闭" : "取消" }}</NButton>
        <NButton type="primary" :loading="starting" :disabled="!canStart" @click="startBatch">
          <template #icon><SvgIcon icon="mdi:cloud-download-outline" /></template>
          {{
            starting
              ? "启动中"
              : isAnyRunning
                ? canStart
                  ? "同步其余"
                  : "同步中"
                : allFinished
                  ? "再次同步"
                  : "开始同步"
          }}
        </NButton>
      </div>
    </template>
  </NModal>
</template>

<style scoped></style>
