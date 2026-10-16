<script setup lang="ts">
import { onMounted, ref, watch } from 'vue';
import { useBoolean, useLoading } from '@sa/hooks';
import { OPEN_STATUSES } from '@/constants/business';
import { itemChangedBus } from '@/utils/event-bus';
import { changeItemStatus, fetchBoard } from '@/service/api';
import { useMetaStore } from '@/store/modules/meta';

/**
 * 项目看板：固定按状态分列，拖动卡片到别的列即流转状态。
 *
 * 只按状态分组——其他分组维度是"换个角度看同一批数据"，用记录台账的筛选就够了。
 */
const metaStore = useMetaStore();
const { loading, startLoading, endLoading } = useLoading();
const { bool: formVisible, setTrue: openForm } = useBoolean();

const columns = ref<Api.Item.BoardColumn[]>([]);
const projectId = ref<number | null>(null);
const onlyOpen = ref(true);
const dragging = ref<Api.Item.ListItem | null>(null);
const dragOverColumn = ref<string | null>(null);

async function load() {
  startLoading();
  try {
    const filters: Api.Item.Filters = { project_id: projectId.value };

    if (onlyOpen.value) filters.status = OPEN_STATUSES;

    const { data } = await fetchBoard(filters);
    columns.value = data ?? [];
  } finally {
    endLoading();
  }
}

function onDragStart(item: Api.Item.ListItem) {
  dragging.value = item;
}

function onDragEnd() {
  dragging.value = null;
  dragOverColumn.value = null;
}

/** 拖到某一列即视为流转到该状态。 */
async function onDrop(columnKey: string) {
  dragOverColumn.value = null;
  const item = dragging.value;
  dragging.value = null;

  if (!item || item.status === columnKey) return;

  try {
    await changeItemStatus(item.id, columnKey as Api.Item.Status);
    window.$message?.success(`${item.code} 已流转`);
  } finally {
    await load();
  }
}

watch([projectId, onlyOpen], load);
onMounted(() => {
  metaStore.load();
  load();
});
itemChangedBus.on(load);
</script>

<template>
  <div class="h-full flex flex-col">
    <PageHeader title="项目看板" subtitle="拖动卡片到其他列即可流转状态">
      <template #actions>
        <NButton type="primary" @click="openForm">
          <template #icon><SvgIcon icon="mdi:plus" /></template>
          新建记录
        </NButton>
      </template>
    </PageHeader>

    <div class="mb-16px flex flex-wrap items-center gap-12px">
      <NSelect
        v-model:value="projectId"
        class="w-180px"
        :options="metaStore.projectOptions"
        placeholder="全部项目"
        clearable
      />
      <NCheckbox v-model:checked="onlyOpen">只看未闭环</NCheckbox>
    </div>

    <!-- content-class 让 NSpin 的内容容器跟着撑满，看板各列才能等高 -->
    <NSpin :show="loading" content-class="h-full">
      <div class="h-full flex gap-16px overflow-x-auto pb-8px">
        <section
          v-for="column in columns"
          :key="column.key"
          class="h-full w-262px shrink-0 flex flex-col rd-10px border border-line bg-sunken transition-colors"
          :class="dragOverColumn === column.key && 'border-primary bg-primary-50'"
          @dragover.prevent="dragOverColumn = column.key"
          @dragleave="dragOverColumn = dragOverColumn === column.key ? null : dragOverColumn"
          @drop.prevent="onDrop(column.key)"
        >
          <div class="flex items-center gap-8px px-16px pt-14px pb-10px">
            <span class="text-13px font-600 text-ink">{{ column.label }}</span>
            <span class="rd-full bg-panel px-8px text-11px leading-18px tabular-nums text-muted">
              {{ column.items.length }}
            </span>
          </div>

          <div class="flex flex-1 flex-col gap-10px overflow-y-auto px-12px pt-4px pb-14px">
            <div
              v-for="item in column.items"
              :key="item.id"
              class="cursor-grab"
              draggable="true"
              @dragstart="onDragStart(item)"
              @dragend="onDragEnd"
            >
              <ItemCard :item="item" />
            </div>
            <p v-if="!column.items.length" class="m-0 py-16px text-center text-12px text-muted">空</p>
          </div>
        </section>
      </div>
    </NSpin>

    <ItemFormDialog v-model:visible="formVisible" :default-project-id="projectId" @saved="load" />
  </div>
</template>

<style scoped></style>
