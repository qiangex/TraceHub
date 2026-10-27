<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import { useBoolean } from "@sa/hooks";
import { deleteCodeRepository } from "@/service/api";
import { useAuth } from "@/hooks/business/auth";
import { useCodeRepositories, useRepositoryTable } from "@/hooks/business/code-repository";
import { useMetaStore } from "@/store/modules/meta";
import SvgIcon from "@/components/custom/svg-icon.vue";
import RepositoryFormDialog from "../modules/repository-form-dialog.vue";
import { createRepositoryColumns } from "../modules/table-columns";

type RepositoryStatusFilter = "all" | "active" | "inactive" | "error";

/** 代码仓库 → 仓库接入。 */
const metaStore = useMetaStore();
const { hasAuth } = useAuth();
const { repositories, loading, loadRepositories } = useCodeRepositories();
const { bool: formVisible, setTrue: openForm } = useBoolean();
const editing = ref<Api.CodeRepository.Repository | null>(null);
const keyword = ref("");
const statusFilter = ref<RepositoryStatusFilter>("all");
const tableThemeOverrides = { borderColor: "var(--th-line)" };

const canAdd = computed(() => hasAuth("repositories:add"));
const canEdit = computed(() => hasAuth("repositories:edit"));
const canRemove = computed(() => hasAuth("repositories:remove"));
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
    repository.repository_key,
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
      canEdit: canEdit.value,
      canRemove: canRemove.value,
      onEdit: openEdit,
      onRemove: remove,
    }),
  filterSources: () => [keyword.value, statusFilter.value],
});

async function refresh() {
  await loadRepositories();
  await loadTable();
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

async function handleSaved() {
  await metaStore.load(true);
  await refresh();
}

function rowKey(row: Api.CodeRepository.Repository) {
  return row.id;
}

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
            placeholder="仓库名称、标识、项目或 SVN 地址"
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

        <div class="ml-auto flex items-center gap-8px max-sm:w-full max-sm:justify-end">
          <NButton v-if="canAdd" size="small" type="primary" @click="openCreate">
            <template #icon><SvgIcon icon="mdi:plus" /></template>
            新增仓库
          </NButton>
          <span class="text-11px text-muted">共 {{ visibleRepositories.length }} 个仓库</span>
        </div>
      </div>

      <div class="flex min-h-0 flex-1 flex-col px-16px pb-16px pt-14px max-sm:px-12px">
        <div class="min-h-240px flex-1 overflow-hidden rd-10px border border-line">
          <NDataTable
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
  </div>
</template>

<style scoped></style>
