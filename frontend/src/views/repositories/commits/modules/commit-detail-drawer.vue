<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { useLoading } from "@sa/hooks";
import { fetchCodeCommitDetail } from "@/service/api";
import { formatDateTime } from "@/utils/common";

defineOptions({
  name: "CommitDetailDrawer",
});

const props = defineProps<{ commitId: number | null }>();
const visible = defineModel<boolean>("visible", { required: true });
const { loading, startLoading, endLoading } = useLoading();
const detail = ref<Api.CodeRepository.CommitDetail | null>(null);
const selectedDiffPath = ref<string | null>(null);
const drawerBodyStyle = {
  padding: "16px",
  height: "100%",
  display: "flex",
  flexDirection: "column",
  minHeight: 0,
  overflow: "hidden",
} as const;

let requestSeq = 0;

const actionMap: Record<string, { label: string; type: "success" | "info" | "error" | "warning" }> =
  {
    A: { label: "新增", type: "success" },
    M: { label: "修改", type: "info" },
    D: { label: "删除", type: "error" },
    R: { label: "替换", type: "warning" },
  };

function actionMeta(action: string) {
  return actionMap[action] ?? { label: action || "变更", type: "default" as const };
}

function normalizeDiffPath(path: string) {
  return path.trim().replaceAll("\\", "/").replace(/^\/+/, "");
}

function diffHeaderPath(line: string, nextLine: string) {
  if (line.startsWith("Index: ")) {
    return line.slice("Index: ".length);
  }
  if (
    ["Added: ", "Modified: ", "Deleted: ", "Copied: "].some((prefix) =>
      line.startsWith(prefix),
    ) &&
    nextLine.startsWith("===")
  ) {
    return line.slice(line.indexOf(": ") + 2);
  }
  if (line.startsWith("Property changes on: ")) {
    return line.slice("Property changes on: ".length);
  }
  return null;
}

function parseDiffByPath(diff: string) {
  const result = new Map<string, string[]>();
  let currentPath: string | null = null;

  diff.split("\n").forEach((line, index, lines) => {
    const headerPath = diffHeaderPath(line, lines[index + 1] ?? "");
    if (headerPath) {
      currentPath = normalizeDiffPath(headerPath);
      if (!result.has(currentPath)) result.set(currentPath, []);
    }
    if (currentPath) result.get(currentPath)?.push(line);
  });

  return result;
}

const diffByPath = computed(() => parseDiffByPath(detail.value?.diff ?? ""));
const selectedPathData = computed(() => {
  if (!detail.value || !selectedDiffPath.value) return null;
  return (
    detail.value.changed_paths.find(
      (path) => normalizeDiffPath(path.path) === selectedDiffPath.value,
    ) ?? null
  );
});
const selectedDiffLines = computed(() =>
  selectedDiffPath.value ? (diffByPath.value.get(selectedDiffPath.value) ?? []) : [],
);

function selectDiffPath(path: string) {
  selectedDiffPath.value = normalizeDiffPath(path);
}

function diffLineClass(line: string) {
  if (
    line.startsWith("Index:") ||
    line.startsWith("===") ||
    line.startsWith("Property changes on:") ||
    line.startsWith("Added:") ||
    line.startsWith("Modified:") ||
    line.startsWith("Deleted:") ||
    line.startsWith("Copied:") ||
    line.startsWith("+++") ||
    line.startsWith("---")
  ) {
    return "diff-line diff-line--meta";
  }
  if (line.startsWith("@@")) return "diff-line diff-line--hunk";
  if (line.startsWith("+")) return "diff-line diff-line--add";
  if (line.startsWith("-")) return "diff-line diff-line--remove";
  return "diff-line";
}

async function load(commitId: number) {
  const seq = ++requestSeq;
  startLoading();
  try {
    const { data, error } = await fetchCodeCommitDetail(commitId);
    if (seq !== requestSeq || error) return;
    detail.value = data ?? null;
    const firstPath =
      data?.changed_paths[0]?.path ?? parseDiffByPath(data?.diff ?? "").keys().next().value;
    selectedDiffPath.value = firstPath ? normalizeDiffPath(firstPath) : null;
  } finally {
    if (seq === requestSeq) endLoading();
  }
}

watch([visible, () => props.commitId], ([show, commitId]) => {
  if (!show || !commitId) return;
  detail.value = null;
  selectedDiffPath.value = null;
  void load(commitId);
});
</script>

<template>
  <NDrawer v-model:show="visible" placement="right" width="min(1180px, 100vw)">
    <NDrawerContent :native-scrollbar="false" :body-content-style="drawerBodyStyle" closable>
      <template #header>
        <div class="flex min-w-0 items-center gap-8px">
          <span>提交详情</span>
          <span v-if="detail" class="font-mono text-13px text-muted">{{ detail.revision_label }}</span>
        </div>
      </template>

      <NSpin
        :show="loading"
        class="min-h-0 flex-1"
        content-class="h-full min-h-0 flex flex-col"
      >
        <div v-if="detail" class="flex min-h-0 flex-1 flex-col gap-14px">
          <section class="shrink-0 rd-8px border border-line px-14px py-12px">
            <div class="flex flex-wrap items-center gap-x-14px gap-y-6px text-12px text-muted">
              <span>{{ detail.repository_name }}</span>
              <span>{{ detail.author_name }}</span>
              <span class="tabular-nums">{{ formatDateTime(detail.committed_at) }}</span>
              <span class="tabular-nums">{{ detail.changed_files }} 个文件</span>
              <span class="tabular-nums text-ok">+{{ detail.added_lines }}</span>
              <span class="tabular-nums text-danger">-{{ detail.deleted_lines }}</span>
              <span v-if="detail.binary_files">{{ detail.binary_files }} 个二进制文件</span>
            </div>
            <p class="mb-0 mt-9px whitespace-pre-wrap break-words text-14px font-500 text-ink">
              {{ detail.message || "无提交说明" }}
            </p>
            <div v-if="detail.items.length" class="mt-9px flex flex-wrap gap-6px">
              <RouterLink
                v-for="item in detail.items"
                :key="item.id"
                :to="{ name: 'item', params: { id: item.id } }"
                class="rd-4px bg-primary-50 px-6px py-2px text-11px text-primary"
              >
                {{ item.code }}
              </RouterLink>
            </div>
          </section>

          <div
            class="grid min-h-0 flex-1 gap-12px overflow-y-auto md:grid-cols-[280px_minmax(0,1fr)] md:overflow-hidden"
          >
            <section
              class="flex min-h-180px min-w-0 flex-col overflow-hidden rd-8px border border-line md:min-h-0"
            >
              <div
                class="flex items-center justify-between border-b border-line bg-sunken px-12px py-9px"
              >
                <h3 class="m-0 text-13px font-600 text-ink">变更文件</h3>
                <span class="text-11px text-muted">{{ detail.changed_paths.length }} 个</span>
              </div>
              <div
                v-if="detail.changed_paths.length"
                class="min-h-0 flex-1 divide-y divide-line overflow-auto"
              >
                <button
                  v-for="path in detail.changed_paths"
                  :key="`${path.action}:${path.path}`"
                  type="button"
                  class="flex w-full cursor-pointer flex-col gap-5px border-0 bg-transparent px-12px py-10px text-left hover:bg-sunken"
                  :class="{
                    'bg-primary-50 hover:bg-primary-50':
                      selectedDiffPath === normalizeDiffPath(path.path),
                  }"
                  @click="selectDiffPath(path.path)"
                >
                  <span class="flex min-w-0 items-start gap-7px">
                    <NTag :type="actionMeta(path.action).type" size="small" :bordered="false">
                      {{ actionMeta(path.action).label }}
                    </NTag>
                    <span class="min-w-0 flex-1 break-all font-mono text-11px text-ink-soft">
                      {{ path.path }}
                    </span>
                  </span>
                  <span class="pl-45px text-10px tabular-nums text-muted">
                    <template v-if="path.binary">二进制文件</template>
                    <template v-else>
                      <span class="text-ok">+{{ path.added_lines ?? 0 }}</span>
                      <span class="ml-5px text-danger">-{{ path.deleted_lines ?? 0 }}</span>
                    </template>
                  </span>
                </button>
              </div>
              <p v-else class="m-0 px-14px py-16px text-center text-12px text-muted">
                没有记录到文件变更
              </p>
            </section>

            <section class="flex min-h-360px min-w-0 flex-col md:min-h-0">
              <div class="mb-8px flex min-w-0 items-center justify-between gap-10px">
                <div class="min-w-0">
                  <h3 class="m-0 text-13px font-600 text-ink">代码差异</h3>
                  <p
                    v-if="selectedPathData"
                    class="m-0 mt-3px break-all font-mono text-10px text-muted"
                  >
                    {{ selectedPathData.path }}
                  </p>
                </div>
                <NTag v-if="detail.diff_truncated" type="warning" size="small" :bordered="false">
                  内容过大，已截断
                </NTag>
              </div>

              <NAlert v-if="detail.diff_error" type="warning" :bordered="false">
                {{ detail.diff_error }}
              </NAlert>
              <div
                v-else-if="selectedDiffLines.length"
                class="diff-viewer min-h-0 flex-1 overflow-auto rd-8px border border-line bg-sunken"
              >
                <pre class="m-0 min-w-max py-8px font-mono text-12px leading-20px"><code><span
                  v-for="(line, index) in selectedDiffLines"
                  :key="index"
                  :class="diffLineClass(line)"
                >{{ line || " " }}</span></code></pre>
              </div>
              <NEmpty
                v-else
                class="flex-1 rd-8px border border-line bg-sunken py-40px"
                description="该文件没有可显示的文本差异"
              />
            </section>
          </div>
        </div>

        <NEmpty
          v-else-if="!loading"
          class="py-60px"
          description="没有拿到提交详情"
        />
      </NSpin>
    </NDrawerContent>
  </NDrawer>
</template>

<style scoped>
.diff-line {
  display: block;
  min-height: 20px;
  padding: 0 14px;
  color: var(--th-ink-soft);
  white-space: pre;
}

.diff-line--meta {
  background: var(--th-sunken);
  color: var(--th-muted);
}

.diff-line--hunk {
  background: var(--th-warn-soft);
  color: var(--th-warn);
}

.diff-line--add {
  background: var(--th-ok-soft);
  color: var(--th-ok);
}

.diff-line--remove {
  background: var(--th-danger-soft);
  color: var(--th-danger);
}
</style>
