<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue';
import { useLoading } from '@sa/hooks';
import { CLOSED_STATUSES, ITEM_STATUSES, OPEN_STATUSES, colorOf, labelOf } from '@/constants/business';
import { itemChangedBus } from '@/utils/event-bus';
import { changeItemStatus, fetchBoard } from '@/service/api';
import { useMetaStore } from '@/store/modules/meta';
import BoardCard from './modules/board-card.vue';
import { BOARD_STATUS_ORDER, boardStatusMeta } from './modules/board-meta';

const metaStore = useMetaStore();
const { loading, startLoading, endLoading } = useLoading();

const columns = ref<Api.Item.BoardColumn[]>([]);
const projectId = ref<number | null>(null);
const onlyOpen = ref(true);
const draggingId = ref<number | null>(null);
const dragOverColumn = ref<string | null>(null);
let requestSequence = 0;

const orderedColumns = computed(() => {
  const rank = new Map(BOARD_STATUS_ORDER.map((status, index) => [status, index]));

  return [...columns.value].sort(
    (a, b) => (rank.get(a.key as Api.Item.Status) ?? 99) - (rank.get(b.key as Api.Item.Status) ?? 99)
  );
});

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
    const filters: Api.Item.Filters = {
      project_id: projectId.value,
      status: onlyOpen.value ? OPEN_STATUSES : undefined
    };
    const { data } = await fetchBoard(filters);

    if (sequence !== requestSequence) return;

    columns.value = data ?? [];
  } finally {
    if (sequence === requestSequence) endLoading();
  }
}

function onDragStart(item: Api.Item.ListItem, event: DragEvent) {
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
    await changeItemStatus(item.id, status);
    window.$message?.success(`${item.code} 已流转`);
  } finally {
    await load();
  }
}

function onDrop(key: string) {
  dragOverColumn.value = null;
  const item = draggingItem.value;
  draggingId.value = null;

  if (!item || item.status === key) return;

  const status = key as Api.Item.Status;
  const closes = CLOSED_STATUSES.includes(status);
  const reopens = CLOSED_STATUSES.includes(item.status);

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

watch([projectId, onlyOpen], load);
onMounted(() => {
  metaStore.load();
  load();
});
itemChangedBus.on(load);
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
        <NCheckbox v-model:checked="onlyOpen" size="small">只看未闭环</NCheckbox>
        <span class="hidden text-12px text-muted lg:inline">拖动卡片即可流转状态</span>
      </template>
    </PageHeader>

    <NSpin :show="loading" class="min-h-0 flex-1" content-class="h-full min-h-0 flex flex-col">
      <div class="th-board-scroll">
        <div class="th-board-lanes">
          <section
            v-for="column in orderedColumns"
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
              <div class="th-board-lane__heading">
                <span class="th-board-lane__title">{{ column.label }}</span>
                <span class="th-board-lane__hint">{{ boardStatusMeta(column.key).hint }}</span>
              </div>
              <span class="th-board-lane__count">{{ column.items.length }}</span>
            </header>

            <div class="th-board-lane__body">
              <div
                v-for="item in column.items"
                :key="item.id"
                class="th-board-card-wrap"
                draggable="true"
                @dragstart="onDragStart(item, $event)"
                @dragend="onDragEnd"
              >
                <BoardCard :item="item" :dragging="draggingId === item.id" />
              </div>

              <div v-if="!column.items.length" class="th-board-lane__empty">
                <SvgIcon icon="mdi:view-column-outline" />
                <span>{{ dragOverColumn === column.key ? '松开即可放到这里' : '暂时没有记录' }}</span>
              </div>
            </div>
          </section>
        </div>
      </div>
    </NSpin>
  </div>
</template>

<style src="./modules/board-theme.css"></style>
