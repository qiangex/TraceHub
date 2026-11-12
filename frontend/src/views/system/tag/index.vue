<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue';
import type { DataTableSortState } from 'naive-ui';
import { deleteTag, fetchTags } from '@/service/api';
import {
  PERM_SYSTEM_TAG_ADD,
  PERM_SYSTEM_TAG_EDIT,
  PERM_SYSTEM_TAG_REMOVE
} from '@/constants/permissions';
import { useMetaStore } from '@/store/modules/meta';
import { useAuth } from '@/hooks/business/use-auth';
import { useNaivePaginatedTable } from '@/hooks/common/table';
import SvgIcon from '@/components/common/svg-icon.vue';
import { createTagColumns } from './modules/table-columns';
import TagFormDialog from './components/tag-form-dialog.vue';

type TagPage = {
  data: Api.Tag.ListItem[];
  pageNum: number;
  pageSize: number;
  total: number;
};

type TagSortKey = 'name' | 'color';

/**
 * 标签管理：给记录打标签，方便按主题检索。
 *
 * 标签是共用字典，增删之后 metaStore 要强制刷新，否则其他页面的下拉还是旧的。
 * 接口一次返回全部标签，查询、排序和分页在前端完成，避免为小字典额外加一套后端分页。
 */
const metaStore = useMetaStore();
const { hasAuth } = useAuth();

const allTags = ref<Api.Tag.ListItem[]>([]);
const keyword = ref('');
const refreshing = ref(false);
const sortState = ref<{ key: TagSortKey; order: 'ascend' | 'descend' } | null>(null);
const formVisible = ref(false);
const editing = ref<Api.Tag.ListItem | null>(null);
const canAdd = computed(() => hasAuth(PERM_SYSTEM_TAG_ADD));
const canEdit = computed(() => hasAuth(PERM_SYSTEM_TAG_EDIT));
const canRemove = computed(() => hasAuth(PERM_SYSTEM_TAG_REMOVE));

const { columns, data, loading, pagination, mobilePagination, columnChecks, getData } = useNaivePaginatedTable<
  TagPage,
  Api.Tag.ListItem
>({
  api: async (): Promise<TagPage> => createTagPage(),
  transform: response => response,
  immediate: false,
  columns: () =>
    createTagColumns({
      rowNumberOf,
      sortOrderOf,
      canEdit: canEdit.value,
      canRemove: canRemove.value,
      onEdit: openEdit,
      onRemove: remove
    }),
  showTotal: false,
  paginationProps: { pageSizes: [10, 20, 50] }
});

const scrollX = computed(() =>
  columns.value.reduce((total, column) => total + Number(column.width ?? column.minWidth ?? 120), 0)
);

function rowNumberOf(rowIndex: number) {
  const { page = 1, pageSize = 10 } = pagination;

  return (page - 1) * pageSize + rowIndex + 1;
}

function sortOrderOf(key: TagSortKey) {
  return sortState.value?.key === key ? sortState.value.order : false;
}

function createTagPage(): TagPage {
  const query = keyword.value.trim().toLocaleLowerCase('zh-CN');
  let rows = allTags.value.filter(tag => {
    if (!query) return true;

    return tag.name.toLocaleLowerCase('zh-CN').includes(query) || tag.color.toLowerCase().includes(query);
  });

  if (sortState.value) {
    const { key, order } = sortState.value;
    const direction = order === 'ascend' ? 1 : -1;

    rows = [...rows].sort((left, right) => {
      const leftValue = key === 'name' ? left.name : left.color;
      const rightValue = key === 'name' ? right.name : right.color;

      return leftValue.localeCompare(rightValue, 'zh-CN') * direction;
    });
  }

  const page = pagination.page ?? 1;
  const pageSize = pagination.pageSize ?? 10;
  const start = (page - 1) * pageSize;

  return {
    data: rows.slice(start, start + pageSize),
    pageNum: page,
    pageSize,
    total: rows.length
  };
}

async function loadTags() {
  refreshing.value = true;
  try {
    const { data: rows } = await fetchTags();
    allTags.value = rows ?? [];

    const pageSize = pagination.pageSize ?? 10;
    const maxPage = Math.max(Math.ceil(allTags.value.length / pageSize), 1);

    if ((pagination.page ?? 1) > maxPage) {
      pagination.page = maxPage;
      return;
    }

    await getData();
  } finally {
    refreshing.value = false;
  }
}

async function refreshAll() {
  await metaStore.load(true);
  await loadTags();
}

function rowKey(row: Api.Tag.ListItem) {
  return row.id;
}

function openCreate() {
  if (!canAdd.value) return;
  editing.value = null;
  formVisible.value = true;
}

function openEdit(tag: Api.Tag.ListItem) {
  if (!canEdit.value) return;
  editing.value = tag;
  formVisible.value = true;
}

function remove(tag: Api.Tag.ListItem) {
  if (!canRemove.value) return;
  window.$dialog?.warning({
    title: '删除标签',
    content: `确认删除标签「${tag.name}」？`,
    positiveText: '删除',
    negativeText: '取消',
    onPositiveClick: async () => {
      const { error } = await deleteTag(tag.id);

      if (error) return;

      window.$message?.success('已删除');
      await refreshAll();
    }
  });
}

function handleSorter(sorter: DataTableSortState | DataTableSortState[] | null) {
  const nextSorter = Array.isArray(sorter) ? sorter[0] : sorter;
  const columnKey = nextSorter?.columnKey;

  if ((columnKey !== 'name' && columnKey !== 'color') || !nextSorter?.order) {
    sortState.value = null;
  } else {
    sortState.value = { key: columnKey, order: nextSorter.order };
  }

  if (pagination.page !== 1) {
    pagination.page = 1;
    return;
  }

  void getData();
}

watch(keyword, async () => {
  if (pagination.page !== 1) {
    pagination.page = 1;
    return;
  }

  await getData();
});

onMounted(() => {
  void loadTags();
});
</script>

<template>
  <div class="flex min-w-0 flex-1 flex-col">
    <div class="card flex min-h-0 min-w-0 flex-1 flex-col overflow-hidden">
      <div class="flex shrink-0 flex-wrap items-center gap-x-10px gap-y-8px border-b border-line px-16px py-12px">
        <div class="flex w-full min-w-0 items-center gap-8px sm:w-auto">
          <NInput
            v-model:value="keyword"
            class="w-full sm:w-260px"
            size="small"
            placeholder="标签名称或颜色"
            clearable
            aria-label="搜索标签"
          >
            <template #prefix><SvgIcon icon="mdi:magnify" /></template>
          </NInput>
        </div>

        <div class="ml-auto flex flex-wrap items-center gap-8px max-sm:w-full max-sm:justify-end">
          <NButton v-if="canAdd" size="small" type="primary" @click="openCreate">
            <template #icon><SvgIcon icon="mdi:plus" /></template>
            新建标签
          </NButton>
          <TableColumnSetting v-model:columns="columnChecks" />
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
            :loading="loading || refreshing"
            :row-key="rowKey"
            :scroll-x="scrollX"
            :pagination="false"
            @update:sorter="handleSorter"
          >
            <template #empty>
              <p class="m-0 py-16px text-center text-12px text-muted">
                {{ keyword ? '没有匹配的标签' : '还没有标签' }}
              </p>
            </template>
          </NDataTable>
        </div>

        <footer v-if="pagination.itemCount" class="mt-12px flex flex-wrap items-center gap-10px">
          <NPagination v-bind="mobilePagination" class="ml-auto" />
        </footer>
      </div>
    </div>

    <TagFormDialog
      v-if="canAdd || canEdit"
      v-model:visible="formVisible"
      :tag="editing"
      @saved="refreshAll"
    />
  </div>
</template>
