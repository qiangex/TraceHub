<script setup lang="ts">
import { computed, onMounted, reactive, ref } from "vue";
import dayjs from "dayjs";
import type { FlatResponseData } from "@sa/axios";
import { fetchCodeCommits } from "@/service/api";
import { useCodeRepositories } from "@/hooks/business/code-repository";
import { pageResultTransform, useNaivePaginatedTable } from "@/hooks/common/table";
import { useMetaStore } from "@/store/modules/meta";
import SvgIcon from "@/components/custom/svg-icon.vue";
import { createCommitColumns } from "../modules/table-columns";

type CommitListResponse = FlatResponseData<
  unknown,
  Api.Common.PageResult<Api.CodeRepository.Commit>
>;

/** 代码仓库 → 提交记录。 */
const metaStore = useMetaStore();
const { repositories, loading: repositoryLoading, loadRepositories } = useCodeRepositories();
const filters = reactive({
  repository_id: null as number | null,
  project_id: null as number | null,
  keyword: "",
});
const dateRange = ref<[number, number] | null>(null);
const tableThemeOverrides = { borderColor: "var(--th-line)" };

const repositoryOptions = computed(() =>
  repositories.value.map((repository) => ({ label: repository.name, value: repository.id })),
);
const canReset = computed(
  () =>
    filters.repository_id != null ||
    filters.project_id != null ||
    Boolean(filters.keyword.trim()) ||
    dateRange.value != null,
);

const { columns, data, loading, pagination, mobilePagination, getData } = useNaivePaginatedTable<
  CommitListResponse,
  Api.CodeRepository.Commit
>({
  api: (): Promise<CommitListResponse> =>
    fetchCodeCommits({
      ...filters,
      keyword: filters.keyword.trim() || null,
      start_date: dateRange.value ? dayjs(dateRange.value[0]).format("YYYY-MM-DD") : null,
      end_date: dateRange.value ? dayjs(dateRange.value[1]).format("YYYY-MM-DD") : null,
      page: pagination.page,
      pageSize: pagination.pageSize,
    }),
  transform: pageResultTransform,
  immediate: false,
  columns: () => createCommitColumns(rowNumberOf),
  paginationProps: { pageSizes: [10, 20, 50, 100] },
});

const scrollX = computed(() =>
  columns.value.reduce(
    (total, column) => total + Number(column.width ?? column.minWidth ?? 120),
    0,
  ),
);

function rowNumberOf(rowIndex: number) {
  const { page = 1, pageSize = 10 } = pagination;

  return (page - 1) * pageSize + rowIndex + 1;
}

function rowKey(row: Api.CodeRepository.Commit) {
  return row.id;
}

async function search() {
  if (pagination.page !== 1) {
    pagination.page = 1;
    return;
  }

  await getData();
}

function resetFilters() {
  filters.repository_id = null;
  filters.project_id = null;
  filters.keyword = "";
  dateRange.value = null;
  void search();
}

onMounted(async () => {
  await Promise.all([metaStore.load(), loadRepositories()]);
  await getData();
});
</script>

<template>
  <div class="flex min-w-0 flex-1 flex-col">
    <section class="card flex min-h-0 min-w-0 flex-1 flex-col overflow-hidden">
      <div class="shrink-0 border-b border-line px-16px py-12px max-sm:px-12px">
        <div class="flex flex-wrap items-end gap-10px">
          <div class="min-w-150px flex-1">
            <label class="field-label">仓库</label>
            <NSelect
              v-model:value="filters.repository_id"
              :options="repositoryOptions"
              :loading="repositoryLoading"
              clearable
              filterable
              placeholder="全部仓库"
            />
          </div>
          <div class="min-w-150px flex-1">
            <label class="field-label">项目</label>
            <NSelect
              v-model:value="filters.project_id"
              :options="metaStore.projectOptions"
              clearable
              filterable
              placeholder="全部项目"
            />
          </div>
          <div class="min-w-180px flex-[1.4]">
            <label class="field-label">提交说明</label>
            <NInput
              v-model:value="filters.keyword"
              clearable
              placeholder="搜索关键词"
              @keyup.enter="search"
            />
          </div>
          <div class="min-w-230px flex-[1.5]">
            <label class="field-label">提交日期</label>
            <NDatePicker v-model:value="dateRange" type="daterange" clearable class="w-full" />
          </div>
        </div>

        <div class="mt-10px flex flex-wrap items-center gap-8px">
          <NButton size="small" type="primary" :loading="loading" @click="search">
            <template #icon><SvgIcon icon="mdi:magnify" /></template>
            查询
          </NButton>
          <NButton size="small" quaternary :disabled="!canReset" @click="resetFilters">
            <template #icon><SvgIcon icon="mdi:backup-restore" /></template>
            重置
          </NButton>
          <span class="ml-auto text-11px text-muted">共 {{ pagination.itemCount }} 条提交</span>
        </div>
      </div>

      <div class="flex min-h-0 flex-1 flex-col px-16px pb-16px pt-14px max-sm:px-12px">
        <div class="mb-9px flex shrink-0 flex-wrap items-baseline gap-8px">
          <h2 class="m-0 text-13px font-600 text-ink">提交明细</h2>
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
            :loading="loading"
            :pagination="false"
            :row-key="rowKey"
            :scroll-x="scrollX"
            :bordered="false"
            :single-line="false"
            :theme-overrides="tableThemeOverrides"
          >
            <template #empty>
              <p class="m-0 py-16px text-center text-12px text-muted">
                {{ canReset ? "没有匹配的提交记录" : "还没有采集到 SVN 提交" }}
              </p>
            </template>
          </NDataTable>
        </div>

        <footer class="mt-12px flex flex-wrap items-center gap-10px">
          <span class="text-12px text-muted">共 {{ pagination.itemCount }} 条提交</span>
          <NPagination v-if="pagination.itemCount" v-bind="mobilePagination" class="ml-auto" />
        </footer>
      </div>
    </section>
  </div>
</template>

<style scoped></style>
