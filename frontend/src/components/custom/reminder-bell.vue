<script setup lang="ts">
import { computed, onMounted, ref } from 'vue';
import { useRouter } from 'vue-router';
import { useBoolean } from '@sa/hooks';
import { itemChangedBus } from '@/utils/event-bus';
import { fetchReminders } from '@/service/api';

/**
 * 顶部提醒铃。
 *
 * 不做已读/未读，也不做推送：打开就能看到当前该关注的记录，点进去直接到详情。
 * 数量为 0 时不显示角标，避免长期挂个红点让人麻木。
 */
defineOptions({
  name: 'ReminderBell'
});

const router = useRouter();
const { bool: open } = useBoolean();

const loading = ref(false);
const onlyMine = ref(true);
const summary = ref<Api.Reminder.Summary>({ total: 0, overdue: 0, due_today: 0, due_soon: 0, stale: 0 });
const items = ref<Api.Reminder.Item[]>([]);

const LEVEL_CLASS: Record<string, string> = {
  danger: 'bg-danger-soft text-danger',
  warning: 'bg-warn-soft text-warn',
  info: 'bg-primary-50 text-primary'
};

const hasAny = computed(() => summary.value.total > 0);

async function load() {
  loading.value = true;
  try {
    const { data } = await fetchReminders(onlyMine.value ? 'mine' : 'all');

    if (!data) return;

    summary.value = data.summary;
    items.value = data.items;
  } finally {
    loading.value = false;
  }
}

async function toggleScope(value: boolean) {
  onlyMine.value = value;
  await load();
}

function openItem(reminder: Api.Reminder.Item) {
  open.value = false;
  router.push({ name: 'item', params: { id: reminder.item.id } });
}

onMounted(load);
// 记录有变动就重新算一次，不用等用户手动刷新
itemChangedBus.on(load);
</script>

<template>
  <NPopover v-model:show="open" trigger="click" placement="bottom-end" :width="400" :padding="0">
    <template #trigger>
      <NButton quaternary circle title="提醒" :loading="loading">
        <template #icon>
          <NBadge :value="summary.total" :max="99" :show="hasAny" dot-type="error">
            <SvgIcon icon="mdi:bell-outline" class="text-icon" />
          </NBadge>
        </template>
      </NButton>
    </template>

    <div class="border-b border-line px-16px py-12px">
      <div class="flex items-center justify-between gap-12px">
        <strong class="text-13px text-ink">提醒</strong>
        <label class="flex cursor-pointer items-center gap-6px text-12px text-muted">
          只看我的
          <NSwitch :value="onlyMine" size="small" @update:value="toggleScope" />
        </label>
      </div>
      <div class="mt-8px flex flex-wrap gap-x-12px gap-y-4px text-12px text-muted">
        <span :class="summary.overdue ? 'font-500 text-danger' : ''">超期 {{ summary.overdue }}</span>
        <span :class="summary.due_today ? 'font-500 text-warn' : ''">今日 {{ summary.due_today }}</span>
        <span>即将到期 {{ summary.due_soon }}</span>
        <span>停滞 {{ summary.stale }}</span>
      </div>
    </div>

    <NSpin :show="loading">
      <p v-if="!items.length" class="m-0 py-40px text-center text-14px text-muted">没有需要关注的记录</p>
      <ul v-else class="m-0 max-h-360px list-none overflow-y-auto p-6px">
        <li v-for="entry in items" :key="`${entry.kind}-${entry.item.id}`">
          <button
            type="button"
            class="flex w-full cursor-pointer items-start gap-10px rd-8px px-10px py-8px text-left transition-colors hover:bg-sunken"
            @click="openItem(entry)"
          >
            <span class="mt-2px shrink-0 rd px-6px text-11px leading-19px" :class="LEVEL_CLASS[entry.level]">
              {{ entry.item.code }}
            </span>
            <span class="min-w-0 flex-1">
              <span class="block truncate text-13px text-ink">{{ entry.detail }}</span>
              <span class="mt-2px block text-12px text-muted">{{ entry.title }}</span>
            </span>
          </button>
        </li>
      </ul>
    </NSpin>
  </NPopover>
</template>

<style scoped></style>
