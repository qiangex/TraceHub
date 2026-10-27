import { computed, ref, watch } from 'vue';
import type { Ref } from 'vue';
import { fetchCodeRepositories } from '@/service/api';
import { useNaivePaginatedTable } from '@/hooks/common/table';

/** 代码仓库二级页面共用的仓库字典加载。 */
export function useCodeRepositories() {
  const repositories = ref<Api.CodeRepository.Repository[]>([]);
  const loading = ref(false);

  async function loadRepositories() {
    loading.value = true;
    try {
      const { data } = await fetchCodeRepositories();
      repositories.value = data ?? [];
    } finally {
      loading.value = false;
    }
  }

  return {
    repositories,
    loading,
    loadRepositories
  };
}

type RepositoryPage = {
  data: Api.CodeRepository.Repository[];
  pageNum: number;
  pageSize: number;
  total: number;
};

interface RepositoryTableOptions {
  /** 整表返回的仓库列表，通常来自 useCodeRepositories。 */
  repositories: Ref<Api.CodeRepository.Repository[]>;
  /** 本地筛选：返回 true 的行才进表格。 */
  isVisible: (repository: Api.CodeRepository.Repository) => boolean;
  /** 列定义；行号由本 hook 计算后回传。 */
  createColumns: (
    rowNumberOf: (index: number) => number
  ) => NaiveUI.TableColumn<Api.CodeRepository.Repository>[];
  /** 参与筛选的响应式来源，变化时回到第一页重新计算。 */
  filterSources: () => unknown[];
}

/**
 * 仓库列表接口整表返回、页面在本地做筛选与分页。
 * 「仓库接入」和「同步状态」两个二级页面这套逻辑完全一致，收在这里免得各写一份
 * （含筛选后条数变少、当前页越界时回退到最后一页的处理）。
 */
export function useRepositoryTable(options: RepositoryTableOptions) {
  const visibleRepositories = computed(() => options.repositories.value.filter(options.isVisible));

  const table = useNaivePaginatedTable<RepositoryPage, Api.CodeRepository.Repository>({
    api: async () => createPage(),
    transform: response => response,
    immediate: false,
    columns: () => options.createColumns(rowNumberOf),
    showTotal: false,
    paginationProps: { pageSizes: [10, 20, 50] }
  });

  const { columns, data, loading, pagination, mobilePagination, getData } = table;

  // useNaivePaginatedTable 不返回 scrollX，和底座 useNaiveTable 的口径一致，这里按列宽自己算。
  const scrollX = computed(() =>
    columns.value.reduce((total, column) => total + Number(column.width ?? column.minWidth ?? 120), 0)
  );

  function rowNumberOf(rowIndex: number) {
    const { page = 1, pageSize = 10 } = pagination;

    return (page - 1) * pageSize + rowIndex + 1;
  }

  function createPage(): RepositoryPage {
    const page = pagination.page ?? 1;
    const pageSize = pagination.pageSize ?? 10;
    const start = (page - 1) * pageSize;

    return {
      data: visibleRepositories.value.slice(start, start + pageSize),
      pageNum: page,
      pageSize,
      total: visibleRepositories.value.length
    };
  }

  async function loadTable() {
    const pageSize = pagination.pageSize ?? 10;
    const maxPage = Math.max(Math.ceil(visibleRepositories.value.length / pageSize), 1);

    if ((pagination.page ?? 1) > maxPage) {
      pagination.page = maxPage;
      return;
    }

    await getData();
  }

  watch(options.filterSources, async () => {
    if (pagination.page !== 1) {
      pagination.page = 1;
      return;
    }

    await getData();
  });

  return {
    columns,
    data,
    loading,
    pagination,
    mobilePagination,
    scrollX,
    visibleRepositories,
    loadTable
  };
}
