<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue';
import dayjs from 'dayjs';
import { fetchOpsChanges } from '@/service/api';
import { OPS_CHANGE_ACTIONS, OPS_ENTITY_TYPES } from '@/constants/ops';
import { useMetaStore } from '@/store/modules/meta';
import { formatDateTimeSeconds } from '@/utils/common';
import { labelOf } from '@/utils/option';

defineOptions({
  name: 'OpsUnitChangePanel'
});

const props = defineProps<{ unitId: number }>();

const metaStore = useMetaStore();
const loading = ref(false);
const changes = ref<Api.Ops.ChangeLog[]>([]);
const filters = reactive<{
  entity_type: Api.Ops.ChangeLog['entity_type'] | null;
  actor_id: number | null;
  range: [number, number] | null;
}>({
  entity_type: null,
  actor_id: null,
  range: null
});
let queryTimer: ReturnType<typeof setTimeout> | null = null;

const queryKey = computed(() =>
  JSON.stringify({
    entity_type: filters.entity_type,
    actor_id: filters.actor_id,
    range: filters.range
  })
);

const events = computed(() => {
  const groups = new Map<string, Api.Ops.ChangeLog[]>();
  for (const log of changes.value) {
    const group = groups.get(log.change_group_id) ?? [];
    group.push(log);
    groups.set(log.change_group_id, group);
  }
  return Array.from(groups.entries()).map(([key, logs]) => ({
    key,
    logs,
    first: logs[0]
  }));
});

watch(queryKey, () => {
  if (queryTimer) clearTimeout(queryTimer);
  queryTimer = setTimeout(() => {
    void load();
  }, 260);
});

watch(
  () => props.unitId,
  () => load()
);

async function load() {
  loading.value = true;
  try {
    const { data, error } = await fetchOpsChanges(props.unitId, {
      entity_type: filters.entity_type,
      actor_id: filters.actor_id,
      occurred_after: filters.range ? dayjs(filters.range[0]).format('YYYY-MM-DD') : null,
      occurred_before: filters.range ? dayjs(filters.range[1]).format('YYYY-MM-DD') : null,
      limit: 500
    });
    if (!error && data) changes.value = data;
  } finally {
    loading.value = false;
  }
}

function resetFilters() {
  Object.assign(filters, {
    entity_type: null,
    actor_id: null,
    range: null
  });
}

function eventTitle(log: Api.Ops.ChangeLog) {
  if (log.action === 'update') {
    return `修改${labelOf(OPS_ENTITY_TYPES, log.entity_type, log.entity_type)}「${log.entity_label}」`;
  }
  return log.label || labelOf(OPS_CHANGE_ACTIONS, log.action, log.action);
}

function timelineType(action: string) {
  if (action === 'create' || action === 'restore' || action === 'attachment_restore') return 'success';
  if (action === 'delete' || action === 'delete_approve' || action === 'attachment_remove') return 'error';
  if (action === 'delete_request' || action === 'lock' || action === 'secret_view') return 'warning';
  if (action === 'delete_reject' || action === 'delete_cancel' || action === 'attachment_add') return 'info';
  return 'default';
}

onMounted(load);

onBeforeUnmount(() => {
  if (queryTimer) clearTimeout(queryTimer);
});
</script>

<template>
  <section class="ops-tab-panel">
    <header class="ops-tab-panel__head">
      <div class="ops-tab-panel__title">
        <span class="ops-tab-panel__icon"><SvgIcon icon="mdi:history" /></span>
        <div>
          <h2>变更记录</h2>
          <p>记录谁在什么时间改了哪个对象；密码只记录“已修改”，不保存明文。</p>
        </div>
      </div>
      <span class="text-11px tabular-nums text-muted">{{ changes.length }} 条流水</span>
    </header>

    <div class="ops-change-toolbar">
      <NSelect
        v-model:value="filters.entity_type"
        class="ops-change-filter"
        size="small"
        :options="OPS_ENTITY_TYPES.map(item => ({ label: item.label, value: item.value }))"
        clearable
        placeholder="对象类型"
        aria-label="对象类型"
      />
      <NSelect
        v-model:value="filters.actor_id"
        class="ops-change-filter"
        size="small"
        :options="metaStore.userOptions"
        clearable
        filterable
        placeholder="操作人"
        aria-label="操作人"
      />
      <NDatePicker
        v-model:value="filters.range"
        class="ops-change-range"
        size="small"
        type="daterange"
        clearable
        placeholder="发生日期"
        aria-label="发生日期"
      />
      <NButton size="small" quaternary :disabled="!filters.entity_type && !filters.actor_id && !filters.range" @click="resetFilters">
        <template #icon><SvgIcon icon="mdi:backup-restore" /></template>
        重置
      </NButton>
      <NButton size="small" quaternary :loading="loading" @click="load">
        <template #icon><SvgIcon icon="mdi:refresh" /></template>
        刷新
      </NButton>
    </div>

    <NSpin :show="loading">
      <div v-if="events.length" class="ops-change-timeline">
        <NTimeline>
          <NTimelineItem
            v-for="event in events"
            :key="event.key"
            :type="timelineType(event.first.action)"
            :time="formatDateTimeSeconds(event.first.occurred_at)"
          >
            <div class="ops-change-event">
              <div class="ops-change-event__head">
                <strong>{{ eventTitle(event.first) }}</strong>
                <span>{{ event.first.actor_name }}</span>
              </div>
              <div v-if="event.first.action === 'update'" class="ops-change-fields">
                <div v-for="field in event.logs" :key="field.id" class="ops-change-field">
                  <span class="ops-change-field__label">{{ field.label ?? field.field }}</span>
                  <template v-if="field.is_secret">
                    <span class="ops-change-field__secret">{{ field.new_value ?? field.old_value ?? '密码已修改' }}</span>
                  </template>
                  <template v-else>
                    <code class="ops-change-value is-old">{{ field.old_value ?? '空' }}</code>
                    <SvgIcon icon="mdi:arrow-right" />
                    <code class="ops-change-value">{{ field.new_value ?? '空' }}</code>
                  </template>
                </div>
              </div>
              <p v-else class="ops-change-event__label">{{ event.first.label }}</p>
              <span v-if="event.first.action !== 'update'" class="ops-change-event__object">
                {{ labelOf(OPS_ENTITY_TYPES, event.first.entity_type) }} · {{ event.first.entity_label }}
              </span>
            </div>
          </NTimelineItem>
        </NTimeline>
      </div>
      <div v-else-if="!loading" class="ops-empty-inline ops-empty-inline--large">
        <SvgIcon icon="mdi:history" />
        <span>当前筛选条件下暂无变更记录</span>
      </div>
    </NSpin>
  </section>
</template>
