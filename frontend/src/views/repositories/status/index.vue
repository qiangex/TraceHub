<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import { useBoolean } from "@sa/hooks";
import { useAuth } from "@/hooks/business/auth";
import { useCodeRepositories } from "@/hooks/business/code-repository";
import { formatDateTime } from "@/utils/common";
import SvgIcon from "@/components/custom/svg-icon.vue";
import RepositorySyncDialog from "../modules/repository-sync-dialog.vue";

type SyncStatusFilter = "all" | "normal" | "error" | "inactive";
type StatusTagType = "default" | "info" | "success" | "error";

interface RepositoryStatusMeta {
  label: string;
  type: StatusTagType;
  icon: string;
  iconClass: string;
  surfaceClass: string;
}

/** 代码仓库 → 同步状态。 */
const { repositories, loading, loadRepositories } = useCodeRepositories();
const { hasAuth } = useAuth();
const { bool: syncVisible, setTrue: openSyncForm } = useBoolean();
const keyword = ref("");
const statusFilter = ref<SyncStatusFilter>("all");
const syncing = ref<Api.CodeRepository.Repository | null>(null);
const selectedRepositoryId = ref<number | null>(null);
const lastLoadedAt = ref<string | null>(null);

const canSync = computed(() => hasAuth("repositories:sync"));
const runningCount = computed(
  () => repositories.value.filter((repository) => repository.sync_status === "running").length,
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

const health = computed(() => {
  if (errorCount.value) {
    return {
      label: `${errorCount.value} 个仓库需要处理`,
      icon: "mdi:alert-circle-outline",
      iconClass: "bg-danger-soft text-danger",
    };
  }
  if (runningCount.value) {
    return {
      label: `${runningCount.value} 个仓库正在同步`,
      icon: "mdi:sync",
      iconClass: "bg-primary-50 text-primary",
    };
  }
  return {
    label: "全部仓库运行正常",
    icon: "mdi:check-decagram-outline",
    iconClass: "bg-ok-soft text-ok",
  };
});

const filteredRepositories = computed(() => {
  const query = keyword.value.trim().toLocaleLowerCase("zh-CN");
  return repositories.value
    .filter((repository) => {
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
    })
    .sort((left, right) => {
      const rank = (repository: Api.CodeRepository.Repository) => {
        if (repository.sync_status === "running") return 0;
        if (repository.last_error) return 1;
        if (repository.is_active) return 2;
        return 3;
      };
      return rank(left) - rank(right) || left.name.localeCompare(right.name, "zh-CN");
    });
});

const selectedRepository = computed(() => {
  const selected =
    filteredRepositories.value.find(
      (repository) => repository.id === selectedRepositoryId.value,
    ) ?? filteredRepositories.value[0];
  return selected ?? null;
});
const selectedStatus = computed(() =>
  selectedRepository.value ? repositoryStatus(selectedRepository.value) : null,
);
const selectedProgress = computed(() => {
  const repository = selectedRepository.value;
  if (!repository || repository.sync_status !== "running") return 0;
  if (!repository.sync_total_revisions) return 0;
  return Math.min(
    100,
    Math.round(
      (repository.sync_processed_revisions / repository.sync_total_revisions) * 100,
    ),
  );
});

function repositoryStatus(repository: Api.CodeRepository.Repository): RepositoryStatusMeta {
  if (repository.sync_status === "running") {
    return {
      label: "同步中",
      type: "info",
      icon: "mdi:sync",
      iconClass: "bg-primary-50 text-primary",
      surfaceClass: "bg-primary-50",
    };
  }
  if (repository.last_error) {
    return {
      label: "同步异常",
      type: "error",
      icon: "mdi:alert-circle-outline",
      iconClass: "bg-danger-soft text-danger",
      surfaceClass: "bg-danger-soft",
    };
  }
  if (!repository.is_active) {
    return {
      label: "已停用",
      type: "default",
      icon: "mdi:pause-circle-outline",
      iconClass: "bg-sunken text-muted",
      surfaceClass: "bg-sunken",
    };
  }
  return {
    label: "正常",
    type: "success",
    icon: "mdi:check-decagram-outline",
    iconClass: "bg-ok-soft text-ok",
    surfaceClass: "bg-ok-soft",
  };
}

function pathRuleLabel(repository: Api.CodeRepository.Repository) {
  const includeCount = repository.include_paths.length;
  const excludeCount = repository.exclude_paths.length;
  if (!includeCount && !excludeCount) return "全部路径";
  if (includeCount && !excludeCount) return `包含 ${includeCount} 条规则`;
  if (!includeCount && excludeCount) return `排除 ${excludeCount} 条规则`;
  return `包含 ${includeCount} 条 · 排除 ${excludeCount} 条`;
}

async function loadData() {
  await loadRepositories();
  lastLoadedAt.value = new Date().toISOString();
}

function resetFilters() {
  keyword.value = "";
  statusFilter.value = "all";
}

function selectRepository(repository: Api.CodeRepository.Repository) {
  selectedRepositoryId.value = repository.id;
}

function openSync(repository: Api.CodeRepository.Repository) {
  syncing.value = repository;
  openSyncForm();
}

onMounted(loadData);
</script>

<template>
  <div class="flex min-w-0 flex-1 flex-col">
    <section class="card flex min-h-0 min-w-0 flex-1 flex-col overflow-hidden">
      <header class="shrink-0 border-b border-line px-16px py-13px max-sm:px-12px">
        <div class="flex flex-wrap items-center gap-x-18px gap-y-12px">
          <div class="flex min-w-0 items-center gap-11px">
            <span
              class="grid h-38px w-38px shrink-0 place-items-center rd-10px text-19px"
              :class="health.iconClass"
            >
              <SvgIcon
                :icon="health.icon"
                :class="{ 'animate-spin': runningCount > 0 && errorCount === 0 }"
              />
            </span>
            <div class="min-w-0">
              <div class="flex items-center gap-8px">
                <h1 class="m-0 text-15px font-650 text-ink">同步监控</h1>
                <span class="text-11px text-muted">最近更新 {{ formatDateTime(lastLoadedAt) }}</span>
              </div>
              <p class="m-0 mt-2px text-12px text-muted">{{ health.label }}</p>
            </div>
          </div>

          <div class="flex items-center gap-16px max-sm:w-full max-sm:justify-between sm:ml-auto">
            <div class="text-center">
              <strong class="block text-18px font-650 tabular-nums text-ink">{{
                repositories.length
              }}</strong>
              <span class="text-10px text-muted">仓库</span>
            </div>
            <div class="h-28px w-1px bg-line"></div>
            <div class="text-center">
              <strong class="block text-18px font-650 tabular-nums text-primary">{{
                runningCount
              }}</strong>
              <span class="text-10px text-muted">同步中</span>
            </div>
            <div class="h-28px w-1px bg-line"></div>
            <div class="text-center">
              <strong
                class="block text-18px font-650 tabular-nums"
                :class="errorCount ? 'text-danger' : 'text-ink'"
              >
                {{ errorCount }}
              </strong>
              <span class="text-10px text-muted">异常</span>
            </div>
            <div class="h-28px w-1px bg-line"></div>
            <div class="text-center">
              <strong class="block text-18px font-650 tabular-nums text-ink">{{
                inactiveCount
              }}</strong>
              <span class="text-10px text-muted">停用</span>
            </div>
          </div>

          <NButton size="small" secondary :loading="loading" @click="loadData">
            <template #icon><SvgIcon icon="mdi:refresh" /></template>
            刷新状态
          </NButton>
        </div>
      </header>

      <div
        class="grid min-h-0 flex-1 overflow-y-auto lg:grid-cols-[340px_minmax(0,1fr)] lg:overflow-hidden"
      >
        <aside
          class="flex min-h-0 min-w-0 flex-col border-b border-line lg:border-b-0 lg:border-r"
        >
          <div class="shrink-0 border-b border-line px-14px py-12px">
            <div class="flex flex-col gap-8px">
              <NInput
                v-model:value="keyword"
                size="small"
                clearable
                placeholder="搜索仓库、项目、revision 或错误"
              >
                <template #prefix><SvgIcon icon="mdi:magnify" /></template>
              </NInput>
              <div class="flex items-center gap-8px">
                <NSelect
                  v-model:value="statusFilter"
                  class="min-w-0 flex-1"
                  size="small"
                  :options="statusOptions"
                  aria-label="同步状态"
                />
                <NButton
                  size="small"
                  secondary
                  :disabled="!canReset"
                  @click="resetFilters"
                >
                  <template #icon><SvgIcon icon="mdi:backup-restore" /></template>
                  重置筛选
                </NButton>
              </div>
              <div class="flex items-center justify-between text-10px text-muted">
                <span>按同步状态优先排序</span>
                <span>{{ filteredRepositories.length }} 个仓库</span>
              </div>
            </div>
          </div>

          <div class="max-h-260px min-h-0 flex-1 overflow-auto p-8px lg:max-h-none">
            <NSpin :show="loading" class="block">
              <div v-if="filteredRepositories.length" class="flex flex-col gap-6px">
                <button
                  v-for="repository in filteredRepositories"
                  :key="repository.id"
                  type="button"
                  class="w-full cursor-pointer border-0 bg-transparent p-0 text-left"
                  @click="selectRepository(repository)"
                >
                  <div
                    class="rd-8px border px-11px py-10px transition-colors"
                    :class="
                      selectedRepository?.id === repository.id
                        ? 'border-primary/30 bg-primary-50'
                        : 'border-transparent hover:border-line hover:bg-sunken'
                    "
                  >
                    <div class="flex min-w-0 items-start gap-9px">
                      <span
                        class="mt-1px grid h-30px w-30px shrink-0 place-items-center rd-8px text-16px"
                        :class="repositoryStatus(repository).iconClass"
                      >
                        <SvgIcon
                          :icon="repositoryStatus(repository).icon"
                          :class="{
                            'animate-spin': repository.sync_status === 'running',
                          }"
                        />
                      </span>
                      <div class="min-w-0 flex-1">
                        <div class="flex items-center gap-7px">
                          <strong class="min-w-0 flex-1 truncate text-13px font-600 text-ink">
                            {{ repository.name }}
                          </strong>
                          <NTag
                            :type="repositoryStatus(repository).type"
                            size="small"
                            :bordered="false"
                          >
                            {{ repositoryStatus(repository).label }}
                          </NTag>
                        </div>
                        <p class="m-0 mt-3px truncate text-10px text-muted">
                          {{ repository.project_name || "未关联项目" }} ·
                          r{{ repository.last_synced_revision }}
                        </p>
                        <p
                          v-if="repository.last_error"
                          class="m-0 mt-4px truncate text-10px text-danger"
                          :title="repository.last_error"
                        >
                          {{ repository.last_error }}
                        </p>
                      </div>
                    </div>
                  </div>
                </button>
              </div>
              <NEmpty
                v-else
                class="py-48px"
                :description="
                  repositories.length ? '没有匹配的仓库状态' : '还没有接入代码仓库'
                "
              />
            </NSpin>
          </div>
        </aside>

        <main class="flex min-h-480px min-w-0 flex-col lg:min-h-0">
          <template v-if="selectedRepository && selectedStatus">
            <div class="shrink-0 border-b border-line px-20px py-15px max-sm:px-14px">
              <div class="flex flex-wrap items-start gap-12px">
                <div class="flex min-w-0 flex-1 items-start gap-11px">
                  <span
                    class="grid h-40px w-40px shrink-0 place-items-center rd-10px text-20px"
                    :class="selectedStatus.iconClass"
                  >
                    <SvgIcon
                      :icon="selectedStatus.icon"
                      :class="{
                        'animate-spin': selectedRepository.sync_status === 'running',
                      }"
                    />
                  </span>
                  <div class="min-w-0">
                    <div class="flex flex-wrap items-center gap-8px">
                      <h2 class="m-0 truncate text-16px font-650 text-ink">
                        {{ selectedRepository.name }}
                      </h2>
                      <NTag :type="selectedStatus.type" size="small" :bordered="false">
                        {{ selectedStatus.label }}
                      </NTag>
                    </div>
                    <p class="m-0 mt-4px break-all font-mono text-11px text-muted">
                      {{ selectedRepository.svn_url || "未配置 SVN 地址" }}
                    </p>
                  </div>
                </div>
                <NButton type="primary" :disabled="!canSync" @click="openSync(selectedRepository)">
                  <template #icon><SvgIcon icon="mdi:cloud-download-outline" /></template>
                  同步仓库
                </NButton>
              </div>
            </div>

            <div class="min-h-0 flex-1 overflow-y-auto p-20px max-sm:p-14px">
              <div class="flex flex-col gap-16px">
                <section class="overflow-hidden rd-10px border border-line">
                  <div
                    class="flex flex-wrap items-center gap-x-12px gap-y-6px px-15px py-12px"
                    :class="selectedStatus.surfaceClass"
                  >
                    <span class="text-12px font-600 text-ink">
                      {{ selectedStatus.label }}
                    </span>
                    <span class="text-11px text-muted">
                      {{
                        selectedRepository.sync_status === "running"
                          ? selectedRepository.sync_message || "正在连接 SVN 并读取提交"
                          : selectedRepository.last_synced_revision
                            ? `已同步至 r${selectedRepository.last_synced_revision}`
                            : "尚未执行首次同步"
                      }}
                    </span>
                    <span class="ml-auto font-mono text-12px font-600 text-ink">
                      r{{ selectedRepository.last_synced_revision }}
                    </span>
                  </div>

                  <div
                    v-if="selectedRepository.sync_status === 'running'"
                    class="border-t border-line px-15px py-13px"
                  >
                    <div class="mb-7px flex items-center justify-between gap-10px text-11px">
                      <span class="text-muted">同步进度</span>
                      <span class="tabular-nums text-ink-soft">
                        {{ selectedRepository.sync_processed_revisions }} /
                        {{ selectedRepository.sync_total_revisions || "-" }}
                      </span>
                    </div>
                    <NProgress
                      type="line"
                      :percentage="selectedProgress"
                      :processing="true"
                      :show-indicator="false"
                      :height="8"
                    />
                  </div>

                  <div v-if="selectedRepository.last_error" class="border-t border-line p-13px">
                    <NAlert type="error" :bordered="false" title="最近一次同步失败">
                      {{ selectedRepository.last_error }}
                    </NAlert>
                  </div>
                </section>

                <div class="grid grid-cols-2 gap-10px xl:grid-cols-4">
                  <div class="rd-8px border border-line px-13px py-11px">
                    <span class="block text-10px text-muted">最后 revision</span>
                    <strong class="mt-3px block font-mono text-15px font-650 text-ink">
                      r{{ selectedRepository.last_synced_revision }}
                    </strong>
                  </div>
                  <div class="rd-8px border border-line px-13px py-11px">
                    <span class="block text-10px text-muted">最后同步</span>
                    <strong class="mt-3px block text-13px font-600 tabular-nums text-ink">
                      {{ formatDateTime(selectedRepository.last_synced_at) }}
                    </strong>
                  </div>
                  <div class="rd-8px border border-line px-13px py-11px">
                    <span class="block text-10px text-muted">关联项目</span>
                    <strong class="mt-3px block truncate text-13px font-600 text-ink">
                      {{ selectedRepository.project_name || "未关联" }}
                    </strong>
                  </div>
                  <div class="rd-8px border border-line px-13px py-11px">
                    <span class="block text-10px text-muted">SVN 账号</span>
                    <strong class="mt-3px block truncate font-mono text-12px font-600 text-ink">
                      {{ selectedRepository.svn_username || "匿名访问" }}
                    </strong>
                  </div>
                </div>

                <section class="rd-10px border border-line">
                  <div class="border-b border-line px-15px py-10px">
                    <h3 class="m-0 text-12px font-600 text-ink">同步配置</h3>
                  </div>
                  <dl class="m-0 grid gap-px bg-line sm:grid-cols-2">
                    <div class="bg-panel px-15px py-11px">
                      <dt class="m-0 text-10px text-muted">路径规则</dt>
                      <dd class="m-0 mt-3px text-12px text-ink-soft">
                        {{ pathRuleLabel(selectedRepository) }}
                      </dd>
                    </div>
                    <div class="bg-panel px-15px py-11px">
                      <dt class="m-0 text-10px text-muted">仓库状态</dt>
                      <dd class="m-0 mt-3px text-12px text-ink-soft">
                        {{ selectedRepository.is_active ? "启用采集" : "暂停采集" }}
                      </dd>
                    </div>
                    <div class="bg-panel px-15px py-11px">
                      <dt class="m-0 text-10px text-muted">SVN 密码</dt>
                      <dd class="m-0 mt-3px text-12px text-ink-soft">
                        {{ selectedRepository.has_svn_password ? "已加密保存" : "未保存" }}
                      </dd>
                    </div>
                    <div class="bg-panel px-15px py-11px">
                      <dt class="m-0 text-10px text-muted">最近任务导入</dt>
                      <dd class="m-0 mt-3px text-12px tabular-nums text-ink-soft">
                        {{ selectedRepository.sync_imported }} 条提交
                      </dd>
                    </div>
                  </dl>
                </section>

                <p class="m-0 text-11px leading-relaxed text-muted">
                  同步会从上次 revision 连续读取到 SVN 当前 HEAD；关闭弹窗不会中断后台任务。
                </p>
              </div>
            </div>
          </template>

          <NEmpty v-else class="m-auto py-80px" description="请选择一个仓库查看同步状态" />
        </main>
      </div>
    </section>

    <RepositorySyncDialog v-model:visible="syncVisible" :repository="syncing" @pulled="loadData" />
  </div>
</template>

<style scoped></style>
