<script setup lang="ts">
import { computed, onMounted, ref, watch } from "vue";
import { useBoolean, useLoading } from "@sa/hooks";
import { deleteCodeRepository } from "@/service/api";
import { useAuth } from "@/hooks/business/auth";
import { useCodeRepositories, useRepositoryTable } from "@/hooks/business/code-repository";
import { useMetaStore } from "@/store/modules/meta";
import SvgIcon from "@/components/custom/svg-icon.vue";
import RepositoryBatchSyncDialog from "../modules/repository-batch-sync-dialog.vue";
import RepositoryFormDialog from "../modules/repository-form-dialog.vue";
import RepositorySyncDialog from "../modules/repository-sync-dialog.vue";
import { createRepositoryColumns } from "../modules/table-columns";

type RepositoryStatusFilter = "all" | "active" | "inactive" | "error";

/** 代码仓库 → 仓库接入。 */
const metaStore = useMetaStore();
const { hasAuth } = useAuth();
const { repositories, loading, loadRepositories } = useCodeRepositories();
const { bool: formVisible, setTrue: openForm } = useBoolean();
const { bool: syncVisible, setTrue: openSyncForm } = useBoolean();
const { bool: batchSyncVisible, setTrue: openBatchSync } = useBoolean();
const editing = ref<Api.CodeRepository.Repository | null>(null);
const syncing = ref<Api.CodeRepository.Repository | null>(null);
const batchSyncTargets = ref<Api.CodeRepository.Repository[]>([]);
const checkedRowKeys = ref<Array<string | number>>([]);
const {
  loading: batchDeleting,
  startLoading: startBatchDeleting,
  endLoading: endBatchDeleting,
} = useLoading();
const keyword = ref("");
const statusFilter = ref<RepositoryStatusFilter>("all");
const tableThemeOverrides = { borderColor: "var(--th-line)" };

const canAdd = computed(() => hasAuth("repositories:add"));
const canSync = computed(() => hasAuth("repositories:sync"));
const canEdit = computed(() => hasAuth("repositories:edit"));
const canRemove = computed(() => hasAuth("repositories:remove"));
const hasSelection = computed(() => canSync.value || canRemove.value);
const selectedRepositories = computed(() =>
  repositories.value.filter(repository => checkedRowKeys.value.includes(repository.id)),
);
const canReset = computed(() => Boolean(keyword.value.trim()) || statusFilter.value !== "all");
const statusOptions = [
  { label: "全部状态", value: "all" },
  { label: "启用中", value: "active" },
  { label: "已停用", value: "inactive" },
  { label: "同步异常", value: "error" },
];

function matchesFilters(repository: Api.CodeRepository.Repository) {
  const query = keyword.value.trim().toLocaleLowerCase("zh-CN");
  const matchesStatus =
    statusFilter.value === "all" ||
    (statusFilter.value === "active" && repository.is_active) ||
    (statusFilter.value === "inactive" && !repository.is_active) ||
    (statusFilter.value === "error" && Boolean(repository.last_error));
  if (!matchesStatus) return false;
  if (!query) return true;

  return [
    repository.name,
    repository.project_name,
    repository.svn_url,
    repository.svn_username,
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
    createRepositoryColumns({
      rowNumberOf,
      hasSelection: hasSelection.value,
      canSync: canSync.value,
      canEdit: canEdit.value,
      canRemove: canRemove.value,
      onSync: openSync,
      onEdit: openEdit,
      onRemove: remove,
    }),
  filterSources: () => [keyword.value, statusFilter.value],
});

async function reloadRows() {
  await loadRepositories();
  await loadTable();
}

async function refresh() {
  checkedRowKeys.value = [];
  await reloadRows();
}

function resetFilters() {
  keyword.value = "";
  statusFilter.value = "all";
}

function openCreate() {
  editing.value = null;
  openForm();
}

function openEdit(repository: Api.CodeRepository.Repository) {
  editing.value = repository;
  openForm();
}

function openSync(repository: Api.CodeRepository.Repository) {
  syncing.value = repository;
  openSyncForm();
}

function syncSelected() {
  const selected = [...selectedRepositories.value];
  if (!selected.length) {
    window.$message?.warning("请先勾选要同步的仓库");
    return;
  }

  batchSyncTargets.value = selected;
  openBatchSync();
}

function remove(repository: Api.CodeRepository.Repository) {
  window.$dialog?.warning({
    title: "删除代码仓库",
    content: `确认删除「${repository.name}」？该仓库已采集的提交记录会一起删除，台账记录不受影响。`,
    positiveText: "删除",
    negativeText: "取消",
    onPositiveClick: async () => {
      const { error } = await deleteCodeRepository(repository.id);
      if (error) return;
      window.$message?.success("已删除");
      await refresh();
    },
  });
}

async function removeSelected() {
  const selected = [...selectedRepositories.value];
  if (!selected.length) {
    window.$message?.warning("请先勾选要删除的仓库");
    return;
  }

  const deletable = selected.filter(repository => repository.sync_status !== "running");
  const skipped = selected.length - deletable.length;
  if (!deletable.length) {
    window.$message?.warning("选中的仓库都在拉取中，请完成后再删除");
    return;
  }

  const preview = deletable
    .slice(0, 5)
    .map(repository => repository.name)
    .join("、");
  const suffix = deletable.length > 5 ? ` 等 ${deletable.length} 个仓库` : "";
  const skippedText = skipped ? `\n\n其中 ${skipped} 个正在拉取，将跳过。` : "";

  window.$dialog?.warning({
    title: "批量删除代码仓库",
    content: `确认删除「${preview}」${suffix}？已采集的提交记录会一起删除，台账记录不受影响。${skippedText}`,
    contentStyle: { whiteSpace: "pre-line" },
    positiveText: "删除",
    negativeText: "取消",
    onPositiveClick: async () => {
      startBatchDeleting();
      try {
        let failed = 0;
        for (const repository of deletable) {
          const { error } = await deleteCodeRepository(repository.id);
          if (error) failed += 1;
        }

        checkedRowKeys.value = [];
        if (failed === deletable.length) {
          window.$message?.error("批量删除失败，请稍后重试");
        } else if (failed) {
          window.$message?.warning(
            `已删除 ${deletable.length - failed} 个，${failed} 个失败${skipped ? `，跳过 ${skipped} 个拉取中的仓库` : ""}`,
          );
        } else {
          window.$message?.success(
            `已删除 ${deletable.length} 个仓库${skipped ? `，跳过 ${skipped} 个拉取中的仓库` : ""}`,
          );
        }
        await reloadRows();
      } finally {
        endBatchDeleting();
      }
    },
  });
}

async function handleSaved() {
  await metaStore.load(true);
  await refresh();
}

async function handleBatchStarted() {
  await reloadRows();
}

async function handleBatchFinished() {
  checkedRowKeys.value = [];
  await reloadRows();
}

function rowKey(row: Api.CodeRepository.Repository) {
  return row.id;
}

watch([keyword, statusFilter], () => {
  checkedRowKeys.value = [];
});

onMounted(async () => {
  await metaStore.load();
  await refresh();
});
</script>

<template>
  <div class="flex min-w-0 flex-1 flex-col">
    <section class="card flex min-h-0 min-w-0 flex-1 flex-col overflow-hidden">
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
            placeholder="仓库名称、项目或 SVN 地址"
          >
            <template #prefix><SvgIcon icon="mdi:magnify" /></template>
          </NInput>
        </div>
        <NSelect
          v-model:value="statusFilter"
          class="w-full sm:w-130px"
          size="small"
          :options="statusOptions"
          aria-label="仓库状态"
        />
        <NButton size="small" quaternary :disabled="!canReset" @click="resetFilters">
          <template #icon><SvgIcon icon="mdi:backup-restore" /></template>
          重置
        </NButton>

        <div
          class="ml-auto flex flex-wrap items-center gap-8px max-sm:w-full max-sm:justify-end"
        >
          <span v-if="checkedRowKeys.length" class="text-11px text-muted">
            已选 {{ checkedRowKeys.length }} 个
          </span>
          <NButton
            v-if="canAdd"
            size="small"
            type="primary"
            @click="openCreate"
          >
            <template #icon><SvgIcon icon="mdi:plus" /></template>
            新增仓库
          </NButton>
          <NButton
            v-if="canRemove"
            size="small"
            type="error"
            :loading="batchDeleting"
            :disabled="!checkedRowKeys.length"
            @click="removeSelected"
          >
            <template #icon><SvgIcon icon="mdi:trash-can-outline" /></template>
            删除{{ checkedRowKeys.length ? ` (${checkedRowKeys.length})` : "" }}
          </NButton>
          <NButton
            v-if="canSync"
            size="small"
            type="primary"
            :disabled="!checkedRowKeys.length"
            @click="syncSelected"
          >
            <template #icon><SvgIcon icon="mdi:cloud-download-outline" /></template>
            同步{{ checkedRowKeys.length ? ` (${checkedRowKeys.length})` : "" }}
          </NButton>
          <span class="text-11px text-muted">共 {{ visibleRepositories.length }} 个仓库</span>
        </div>
      </div>

      <div class="flex min-h-0 flex-1 flex-col px-16px pb-16px pt-14px max-sm:px-12px">
        <div class="min-h-240px flex-1 overflow-hidden rd-10px border border-line">
          <NDataTable
            v-model:checked-row-keys="checkedRowKeys"
            remote
            flex-height
            size="small"
            class="h-full"
            :bordered="false"
            :single-line="false"
            :columns="columns"
            :data="data"
            :loading="loading || tableLoading"
            :row-key="rowKey"
            :scroll-x="scrollX"
            :pagination="false"
            :theme-overrides="tableThemeOverrides"
          >
            <template #empty>
              <p class="m-0 py-16px text-center text-12px text-muted">
                {{ canReset ? "没有匹配的代码仓库" : "还没有接入代码仓库" }}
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

    <RepositoryFormDialog
      v-model:visible="formVisible"
      :repository="editing"
      @saved="handleSaved"
    />
    <RepositorySyncDialog
      v-model:visible="syncVisible"
      :repository="syncing"
      @pulled="refresh"
    />
    <RepositoryBatchSyncDialog
      v-model:visible="batchSyncVisible"
      :repositories="batchSyncTargets"
      @started="handleBatchStarted"
      @finished="handleBatchFinished"
    />
  </div>
</template>

<style scoped></style>
