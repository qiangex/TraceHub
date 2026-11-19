<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref, watch } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import { useLoading } from '@sa/hooks';
import { ITEM_CLOSED_STATUSES, ITEM_OPEN_STATUSES, ITEM_STATUSES } from '@/constants/item';
import { colorOf, labelOf } from '@/utils/option';
import { itemChangedBus } from '@/utils/event-bus';
import { changeItemStatus, fetchItemBoard } from '@/service/api';
import { useMetaStore } from '@/store/modules/meta';
import { useAuth } from '@/hooks/business/use-auth';
import { PERM_ITEM_EDIT } from '@/constants/permissions';
import ItemDrawer from '@/components/custom/item-drawer.vue';
import BoardCard from './components/board-card.vue';
import { BOARD_STATUS_ORDER, boardStatusMeta } from './modules/board-meta';

const route = useRoute();
const router = useRouter();
const metaStore = useMetaStore();
const { hasAuth } = useAuth();
const { loading, startLoading, endLoading } = useLoading();
const BOARD_COLUMN_PAGE_SIZE = 50;
const canEdit = computed(() => hasAuth(PERM_ITEM_EDIT));

function queryNumber(value: unknown): number | null {
  const raw = Array.isArray(value) ? value[0] : value;
  const parsed = typeof raw === 'string' ? Number(raw) : Number.NaN;

  return Number.isInteger(parsed) && parsed > 0 ? parsed : null;
}

const columns = ref<Api.Item.BoardColumn[]>([]);
const loadError = ref(false);
const projectId = ref<number | null>(queryNumber(route.query.project_id));
const showClosed = ref(route.query.closed === '1');
const draggingId = ref<number | null>(null);
const dragOverColumn = ref<string | null>(null);
const columnPages = ref<Record<string, number>>({});
const loadingColumns = ref<Record<string, boolean>>({});
const drawerVisible = ref(false);
const drawerItemId = ref<number | null>(null);
let requestSequence = 0;

const orderedColumns = computed(() => {
  const rank = new Map(BOARD_STATUS_ORDER.map((status, index) => [status, index]));

  return [...columns.value].sort(
    (left, right) =>
      (rank.get(left.key as Api.Item.Status) ?? 99) - (rank.get(right.key as Api.Item.Status) ?? 99)
  );
});

const activeColumns = computed(() =>
  orderedColumns.value.filter(column => ITEM_OPEN_STATUSES.includes(column.key as Api.Item.Status))
);
const closedColumns = computed(() =>
  orderedColumns.value.filter(column => ITEM_CLOSED_STATUSES.includes(column.key as Api.Item.Status))
);
const activeTotal = computed(() => activeColumns.value.reduce((total, column) => total + column.total, 0));
const closedTotal = computed(() => closedColumns.value.reduce((total, column) => total + column.total, 0));
const allItems = computed(() => orderedColumns.value.flatMap(column => column.items));
const draggingItem = computed(() => allItems.value.find(item => item.id === draggingId.value) ?? null);

function statusColor(key: string) {
  return colorOf(ITEM_STATUSES, key as Api.Item.Status);
}

function laneStyle(key: string) {
  return { '--lane-accent': statusColor(key) };
}

async function load() {
  const sequence = ++requestSequence;
  startLoading();
  try {
    const { data, error } = await fetchItemBoard({
      project_id: projectId.value,
      page: 1,
      pageSize: BOARD_COLUMN_PAGE_SIZE
    });

    if (sequence !== requestSequence) return;

    loadError.value = Boolean(error);
    columns.value = data ?? [];
    columnPages.value = Object.fromEntries(columns.value.map(column => [column.key, 1]));
    loadingColumns.value = {};
  } finally {
    if (sequence === requestSequence) endLoading();
  }
}

function hasMore(column: Api.Item.BoardColumn) {
  return column.items.length < column.total;
}

function columnCountLabel(column: Api.Item.BoardColumn) {
  return hasMore(column) ? `${column.items.length} / ${column.total}` : String(column.total);
}

async function loadMore(column: Api.Item.BoardColumn) {
  if (loading.value || loadingColumns.value[column.key] || !hasMore(column)) return;

  const sequence = requestSequence;
  const nextPage = (columnPages.value[column.key] ?? 1) + 1;
  loadingColumns.value[column.key] = true;
  try {
    const { data, error } = await fetchItemBoard({
      project_id: projectId.value,
      status: [column.key as Api.Item.Status],
      page: nextPage,
      pageSize: BOARD_COLUMN_PAGE_SIZE
    });

    if (sequence !== requestSequence || error) return;

    const incoming = data?.find(entry => entry.key === column.key);
    const target = columns.value.find(entry => entry.key === column.key);
    if (!incoming || !target) return;

    const existingIds = new Set(target.items.map(item => item.id));
    target.items.push(...incoming.items.filter(item => !existingIds.has(item.id)));
    target.total = incoming.total;
    columnPages.value[column.key] = nextPage;
  } finally {
    loadingColumns.value[column.key] = false;
  }
}

function syncQuery() {
  const currentProject = typeof route.query.project_id === 'string' ? route.query.project_id : undefined;
  const currentClosed = route.query.closed === '1';
  const nextProject = projectId.value ? String(projectId.value) : undefined;
  const nextClosed = showClosed.value;

  if (currentProject === nextProject && currentClosed === nextClosed) return;

  const query = { ...route.query };
  if (nextProject) query.project_id = nextProject;
  else delete query.project_id;
  if (nextClosed) query.closed = '1';
  else delete query.closed;

  void router.replace({ query });
}

function onDragStart(item: Api.Item.ListItem, event: DragEvent) {
  if (!canEdit.value) {
    event.preventDefault();
    return;
  }

  draggingId.value = item.id;
  if (!event.dataTransfer) return;

  event.dataTransfer.effectAllowed = 'move';
  event.dataTransfer.setData('text/plain', String(item.id));
}

function onDragEnd() {
  draggingId.value = null;
  dragOverColumn.value = null;
}

function onDragOver(key: string, event: DragEvent) {
  event.preventDefault();
  if (!canEdit.value) return;
  if (draggingId.value) dragOverColumn.value = key;
}

function onDragLeave(key: string, event: DragEvent) {
  const lane = event.currentTarget as HTMLElement;
  const next = event.relatedTarget as Node | null;

  if (next && lane.contains(next)) return;
  if (dragOverColumn.value === key) dragOverColumn.value = null;
}

async function applyDrop(item: Api.Item.ListItem, status: Api.Item.Status) {
  try {
    const { error } = await changeItemStatus(item.id, status);

    if (error) return;

    window.$message?.success(`${item.code} 已流转`);
  } finally {
    await load();
  }
}

function changeStatus(item: Api.Item.ListItem, status: Api.Item.Status) {
  if (!canEdit.value) return;
  if (item.status === status) return;

  const closes = ITEM_CLOSED_STATUSES.includes(status);
  const reopens = ITEM_CLOSED_STATUSES.includes(item.status);

  if (!closes && !reopens) {
    void applyDrop(item, status);
    return;
  }

  window.$dialog?.warning({
    title: closes ? '确认结束记录' : '确认重新打开记录',
    content: closes
      ? `确认将 ${item.code}「${item.title}」移动到「${labelOf(ITEM_STATUSES, status)}」？结束后不再计入未闭环和超期。`
      : `确认将 ${item.code}「${item.title}」从「${labelOf(ITEM_STATUSES, item.status)}」移动到「${labelOf(ITEM_STATUSES, status)}」？该记录会重新计入未闭环。`,
    positiveText: closes ? '确认结束' : '确认重新打开',
    negativeText: '取消',
    onPositiveClick: async () => {
      await applyDrop(item, status);
    }
  });
}

function onDrop(key: string) {
  dragOverColumn.value = null;
  const item = draggingItem.value;
  draggingId.value = null;

  if (!item || !canEdit.value) return;

  changeStatus(item, key as Api.Item.Status);
}

function toggleArchive() {
  if (draggingId.value) return;

  showClosed.value = !showClosed.value;
}

function openItem(item: Api.Item.ListItem) {
  if (draggingId.value) return;

  drawerItemId.value = item.id;
  drawerVisible.value = true;
}

watch(projectId, () => {
  syncQuery();
  void load();
});
watch(showClosed, syncQuery);
onMounted(() => {
  metaStore.load();
  load();
});
itemChangedBus.on(load);
onUnmounted(() => itemChangedBus.off(load));
</script>

<template>
  <div class="th-board-page flex h-full min-h-0 flex-col">
    <PageHeader>
      <template #left>
        <NSelect
          v-model:value="projectId"
          class="w-200px"
          size="small"
          filterable
          clearable
          :options="metaStore.projectOptions"
          placeholder="全部项目"
        />
        <span class="th-board-page__stat">
          <i />
          {{ activeTotal }} 条在办
        </span>
        <span v-if="showClosed" class="th-board-page__stat is-muted">{{ closedTotal }} 条已结束</span>
        <span v-if="canEdit" class="th-board-page__drag-hint inline-flex">
          <SvgIcon icon="mdi:cursor-move" />
          拖动卡片流转状态
        </span>
        <span v-else class="th-board-page__drag-hint inline-flex">
          <SvgIcon icon="mdi:eye-outline" />
          只读：当前账号无编辑权限
        </span>
      </template>
    </PageHeader>

    <NSpin :show="loading" class="min-h-0 flex-1" content-class="h-full min-h-0 flex flex-col">
      <PageError
        v-if="loadError && !columns.length"
        class="flex-1"
        title="看板加载失败"
        message="没有拿到看板列和记录，请检查后端服务后重试。"
        @retry="load"
      />

      <div v-else class="th-board-stage">
        <div class="th-board-workarea">
          <div class="th-board-scroll">
            <div class="th-board-lanes">
              <section
                v-for="column in activeColumns"
                :key="column.key"
                class="th-board-lane"
                :class="{ 'is-drop-target': dragOverColumn === column.key }"
                :style="laneStyle(column.key)"
                @dragover="onDragOver(column.key, $event)"
                @dragleave="onDragLeave(column.key, $event)"
                @drop.prevent="onDrop(column.key)"
              >
                <header class="th-board-lane__head">
                  <span class="th-board-lane__icon">
                    <SvgIcon :icon="boardStatusMeta(column.key).icon" />
                  </span>
                  <span class="th-board-lane__heading">
                    <strong>{{ column.label }}</strong>
                    <small>{{ boardStatusMeta(column.key).hint }}</small>
                  </span>
                  <span class="th-board-lane__count" :title="`已加载 ${columnCountLabel(column)} 条`">
                    {{ columnCountLabel(column) }}
                  </span>
                </header>

                <div class="th-board-lane__body">
                  <div
                    v-for="item in column.items"
                    :key="item.id"
                    class="th-board-card-wrap"
                    :class="{ 'is-readonly': !canEdit }"
                    :draggable="canEdit"
                    @dragstart="onDragStart(item, $event)"
                    @dragend="onDragEnd"
                  >
                    <BoardCard
                      :item="item"
                      :dragging="draggingId === item.id"
                      :can-edit="canEdit"
                      @change-status="changeStatus(item, $event)"
                      @open="openItem(item)"
                    />
                  </div>

                  <NButton
                    v-if="hasMore(column)"
                    class="th-board-lane__more"
                    size="tiny"
                    quaternary
                    block
                    :loading="Boolean(loadingColumns[column.key])"
                    @click="loadMore(column)"
                  >
                    加载更多（{{ column.items.length }} / {{ column.total }}）
                  </NButton>

                  <div v-if="!column.items.length" class="th-board-lane__empty">
                    <span class="th-board-lane__empty-icon">
                      <SvgIcon
                        :icon="
                          dragOverColumn === column.key ? 'mdi:arrow-down-bold-circle-outline' : 'mdi:inbox-outline'
                        "
                      />
                    </span>
                    <strong>
                      {{ dragOverColumn === column.key ? '松开即可流转到这里' : '这一列还没有记录' }}
                    </strong>
                    <small>
                      {{ dragOverColumn === column.key ? '卡片会移动到当前状态' : boardStatusMeta(column.key).hint }}
                    </small>
                  </div>
                </div>
              </section>
            </div>
          </div>

          <section class="th-board-archive" :class="{ 'is-open': showClosed }">
            <component
              :is="draggingId ? 'div' : 'button'"
              class="th-board-archive__head"
              :class="{ 'is-static': Boolean(draggingId) }"
              :type="draggingId ? undefined : 'button'"
              :aria-expanded="draggingId ? undefined : showClosed"
              @click="toggleArchive"
            >
              <div class="th-board-archive__identity">
                <span class="th-board-archive__icon">
                  <SvgIcon icon="mdi:archive-outline" />
                </span>
                <span class="th-board-archive__copy">
                  <strong>已结束归档</strong>
                  <small v-if="showClosed">{{ closedTotal }} 条记录</small>
                  <small v-else>完成和不再跟进的记录</small>
                </span>
              </div>

              <div v-if="draggingId" class="th-board-archive__drops">
                <span class="th-board-archive__drop-label">结束为</span>
                <div
                  v-for="column in closedColumns"
                  :key="column.key"
                  class="th-board-archive__drop"
                  :class="{ 'is-drop-target': dragOverColumn === column.key }"
                  :style="laneStyle(column.key)"
                  @dragover="onDragOver(column.key, $event)"
                  @dragleave="onDragLeave(column.key, $event)"
                  @drop.prevent="onDrop(column.key)"
                >
                  <SvgIcon :icon="boardStatusMeta(column.key).icon" />
                  <span>{{ column.label }}</span>
                  <span v-if="showClosed" class="th-board-archive__drop-count">
                    {{ column.total }}
                  </span>
                </div>
              </div>

              <span v-else class="th-board-archive__toggle" aria-hidden="true">
                <span>{{ showClosed ? '收起' : '展开' }}</span>
                <SvgIcon :icon="showClosed ? 'mdi:chevron-down' : 'mdi:chevron-up'" />
              </span>
            </component>

            <div v-if="showClosed" class="th-board-archive__panel">
              <div class="th-board-archive__groups">
                <section
                  v-for="column in closedColumns"
                  :key="column.key"
                  class="th-board-archive__group"
                  :style="laneStyle(column.key)"
                >
                  <header class="th-board-archive__group-head">
                    <span class="th-board-archive__group-icon">
                      <SvgIcon :icon="boardStatusMeta(column.key).icon" />
                    </span>
                    <span class="th-board-archive__group-title">{{ column.label }}</span>
                    <span class="th-board-archive__group-count">
                      {{ columnCountLabel(column) }}
                    </span>
                  </header>

                  <div class="th-board-archive__group-body">
                    <div
                      v-for="item in column.items"
                      :key="item.id"
                      class="th-board-card-wrap"
                      :class="{ 'is-readonly': !canEdit }"
                      :draggable="canEdit"
                      @dragstart="onDragStart(item, $event)"
                      @dragend="onDragEnd"
                    >
                      <BoardCard
                        :item="item"
                        :dragging="draggingId === item.id"
                        :can-edit="canEdit"
                        @change-status="changeStatus(item, $event)"
                        @open="openItem(item)"
                      />
                    </div>

                    <NButton
                      v-if="hasMore(column)"
                      class="th-board-archive__group-more"
                      size="tiny"
                      quaternary
                      block
                      :loading="Boolean(loadingColumns[column.key])"
                      @click="loadMore(column)"
                    >
                      加载更多（{{ column.items.length }} / {{ column.total }}）
                    </NButton>

                    <div v-if="!column.items.length" class="th-board-archive__empty">暂无{{ column.label }}记录</div>
                  </div>
                </section>
              </div>
            </div>
          </section>
        </div>
      </div>
    </NSpin>

    <ItemDrawer v-model:visible="drawerVisible" :item-id="drawerItemId" />
  </div>
</template>

<style src="@/styles/pages/ledger/board.css"></style>
