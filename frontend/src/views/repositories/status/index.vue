<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import { useBoolean } from "@sa/hooks";
import { useAuth } from "@/hooks/business/auth";
import { useCodeRepositories, useRepositoryTable } from "@/hooks/business/code-repository";
import SvgIcon from "@/components/custom/svg-icon.vue";
import RepositorySyncDialog from "../modules/repository-sync-dialog.vue";
import { createStatusColumns } from "../modules/table-columns";

type SyncStatusFilter = "all" | "normal" | "error" | "inactive";

/** 代码仓库 → 同步状态。 */
const { repositories, loading, loadRepositories } = useCodeRepositories();
const { hasAuth } = useAuth();
const { bool: syncVisible, setTrue: openSyncForm } = useBoolean();
const keyword = ref("");
const statusFilter = ref<SyncStatusFilter>("all");
const syncing = ref<Api.CodeRepository.Repository | null>(null);
const tableThemeOverrides = { borderColor: "var(--th-line)" };

const canSync = computed(() => hasAuth("repositories:sync"));
const activeCount = computed(
  () => repositories.value.filter((repository) => repository.is_active).length,
);
const inactiveCount = computed(
  () => repositories.value.filter((repository) => !repository.is_active).length,
);
const errorCount = computed(
  () => repositories.value.filter((repository) => Boolean(repository.last_error)).length,
);
const canReset = computed(() => Boolean(keyword.value.trim()) || statusFilter.value !== "all");
const statusOptions = [
  { label: "全部状态", value: "all" },
  { label: "正常", value: "normal" },
  { label: "同步异常", value: "error" },
  { label: "已停用", value: "inactive" },
];

function matchesFilters(repository: Api.CodeRepository.Repository) {
  const query = keyword.value.trim().toLocaleLowerCase("zh-CN");
  const matchesStatus =
    statusFilter.value === "all" ||
    (statusFilter.value === "normal" && repository.is_active && !repository.last_error) ||
    (statusFilter.value === "error" && Boolean(repository.last_error)) ||
    (statusFilter.value === "inactive" && !repository.is_active);
  if (!matchesStatus) return false;
  if (!query) return true;

  return [
    repository.name,
    repository.project_name,
    repository.svn_username,
    repository.last_error,
    `r${repository.last_synced_revision}`,
  ]
    .filter(Boolean)
    .some((value) => value!.toLocaleLowerCase("zh-CN").includes(query));
}

const {
  columns,
  data,
  loading: tableLoading,
  pagination,
  mobilePagination,
  scrollX,
  visibleRepositories,
  loadTable,
} = useRepositoryTable({
  repositories,
  isVisible: matchesFilters,
  createColumns: (rowNumberOf) =>
    createStatusColumns({
      rowNumberOf,
      canSync: canSync.value,
      onSync: openSync,
    }),
  filterSources: () => [keyword.value, statusFilter.value],
});

async function loadData() {
  await loadRepositories();
  await loadTable();
}

function resetFilters() {
  keyword.value = "";
  statusFilter.value = "all";
}

function openSync(repository: Api.CodeRepository.Repository) {
  syncing.value = repository;
  openSyncForm();
}

function rowKey(row: Api.CodeRepository.Repository) {
  return row.id;
}

onMounted(loadData);
</script>

<template>
  <div class="flex min-w-0 flex-1 flex-col">
    <section class="card flex min-h-0 min-w-0 flex-1 flex-col overflow-hidden">
      <div class="grid shrink-0 grid-cols-2 gap-px border-b border-line bg-line lg:grid-cols-4">
        <div class="flex items-center gap-10px bg-panel px-16px py-14px max-sm:px-12px">
          <span
            class="grid h-34px w-34px shrink-0 place-items-center rd-10px bg-primary-soft text-18px text-primary"
          >
            <SvgIcon icon="mdi:source-repository-multiple" />
          </span>
          <div class="min-w-0">
            <strong class="block text-22px font-650 tabular-nums text-ink">{{
              repositories.length
            }}</strong>
            <span class="block text-11px text-muted">仓库总数</span>
          </div>
        </div>
        <div class="flex items-center gap-10px bg-panel px-16px py-14px max-sm:px-12px">
          <span
            class="grid h-34px w-34px shrink-0 place-items-center rd-10px bg-ok-soft text-18px text-ok"
          >
            <SvgIcon icon="mdi:check-decagram-outline" />
          </span>
          <div class="min-w-0">
            <strong class="block text-22px font-650 tabular-nums text-ok">{{ activeCount }}</strong>
            <span class="block text-11px text-muted">启用中</span>
          </div>
        </div>
        <div class="flex items-center gap-10px bg-panel px-16px py-14px max-sm:px-12px">
          <span
            class="grid h-34px w-34px shrink-0 place-items-center rd-10px bg-danger-soft text-18px text-danger"
          >
            <SvgIcon icon="mdi:alert-circle-outline" />
          </span>
          <div class="min-w-0">
            <strong
              class="block text-22px font-650 tabular-nums"
              :class="errorCount ? 'text-danger' : 'text-ink'"
            >
              {{ errorCount }}
            </strong>
            <span class="block text-11px text-muted">同步异常</span>
          </div>
        </div>
        <div class="flex items-center gap-10px bg-panel px-16px py-14px max-sm:px-12px">
          <span
            class="grid h-34px w-34px shrink-0 place-items-center rd-10px bg-warn-soft text-18px text-warn"
          >
            <SvgIcon icon="mdi:pause-circle-outline" />
          </span>
          <div class="min-w-0">
            <strong class="block text-22px font-650 tabular-nums text-ink">{{
              inactiveCount
            }}</strong>
            <span class="block text-11px text-muted">已停用</span>
          </div>
        </div>
      </div>

      <div
        class="flex shrink-0 flex-wrap items-center gap-x-10px gap-y-8px border-b border-line px-16px py-12px"
      >
        <div class="flex w-full min-w-0 items-center gap-8px sm:w-auto">
          <span class="shrink-0 text-12px text-muted">搜索</span>
          <NInput
            v-model:value="keyword"
            class="w-full sm:w-260px"
            size="small"
            clearable
            placeholder="仓库、项目、revision 或错误"
          >
            <template #prefix><SvgIcon icon="mdi:magnify" /></template>
          </NInput>
        </div>
        <NSelect
          v-model:value="statusFilter"
          class="w-full sm:w-130px"
          size="small"
          :options="statusOptions"
          aria-label="同步状态"
        />
        <NButton size="small" quaternary :disabled="!canReset" @click="resetFilters">
          <template #icon><SvgIcon icon="mdi:backup-restore" /></template>
          重置
        </NButton>

        <div class="ml-auto flex items-center gap-8px max-sm:w-full max-sm:justify-end">
          <span class="text-11px text-muted">共 {{ visibleRepositories.length }} 个仓库</span>
        </div>
      </div>

      <div class="flex min-h-0 flex-1 flex-col px-16px pb-16px pt-14px max-sm:px-12px">
        <div class="mb-9px flex shrink-0 flex-wrap items-baseline gap-8px">
          <h2 class="m-0 text-13px font-600 text-ink">仓库同步</h2>
          <span class="text-11px text-muted">{{ pagination.itemCount }} 条</span>
        </div>

        <div class="min-h-240px flex-1 overflow-hidden rd-10px border border-line">
          <NDataTable
            remote
            flex-height
            size="small"
            class="h-full"
            :columns="columns"
            :data="data"
            :loading="loading || tableLoading"
            :row-key="rowKey"
            :scroll-x="scrollX"
            :bordered="false"
            :single-line="false"
            :pagination="false"
            :theme-overrides="tableThemeOverrides"
          >
            <template #empty>
              <p class="m-0 py-16px text-center text-12px text-muted">
                {{ canReset ? "没有匹配的仓库状态" : "还没有接入代码仓库" }}
              </p>
            </template>
          </NDataTable>
        </div>

        <footer class="mt-12px flex flex-wrap items-center gap-10px">
          <span class="text-12px text-muted">共 {{ pagination.itemCount }} 个仓库</span>
          <NPagination v-if="pagination.itemCount" v-bind="mobilePagination" class="ml-auto" />
        </footer>
      </div>
    </section>

    <RepositorySyncDialog
      v-model:visible="syncVisible"
      :repository="syncing"
      @pulled="loadData"
    />
  </div>
</template>

<style scoped></style>
