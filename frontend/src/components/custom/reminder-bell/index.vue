<script setup lang="ts">
import { NBadge, NButton, NPopover, NSpin, NSwitch } from 'naive-ui'
import { Bell } from 'lucide-vue-next'
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'

import { useBoolean } from '@/hooks/common/use-boolean'
import { fetchReminders } from '@/service/api'
import type { Reminder, ReminderSummary } from '@/typings/api'
import { itemChangedBus } from '@/utils/event-bus'

/**
 * 顶部提醒铃。
 *
 * 不做已读/未读，也不做推送：打开就能看到当前该关注的记录，点进去直接到详情。
 * 数量为 0 时不显示角标，避免长期挂个红点让人麻木。
 */
const router = useRouter()

const loading = ref(false)
const onlyMine = ref(true)
const summary = ref<ReminderSummary>({ total: 0, overdue: 0, due_today: 0, due_soon: 0, stale: 0 })
const items = ref<Reminder[]>([])
const { bool: open } = useBoolean()

const LEVEL_STYLE: Record<string, string> = {
  danger: 'bg-danger-soft text-danger',
  warning: 'bg-warn-soft text-warn',
  info: 'bg-accent-soft text-accent',
}

const hasAny = computed(() => summary.value.total > 0)

async function load() {
  loading.value = true
  try {
    const data = await fetchReminders(onlyMine.value ? 'mine' : 'all')
    summary.value = data.summary
    items.value = data.items
  } finally {
    loading.value = false
  }
}

function openItem(reminder: Reminder) {
  open.value = false
  router.push({ name: 'item-detail', params: { id: reminder.item.id } })
}

onMounted(load)
// 记录有变动就重新算一次，不用等用户手动刷新
itemChangedBus.on(load)
</script>

<template>
  <NPopover v-model:show="open" trigger="click" placement="bottom-end" :width="400" :padding="0">
    <template #trigger>
      <NButton quaternary circle :loading="loading">
        <template #icon>
          <NBadge :value="summary.total" :max="99" :show="hasAny" dot-type="error">
            <Bell :size="17" />
          </NBadge>
        </template>
      </NButton>
    </template>

    <div class="border-b border-line px-4 py-3">
      <div class="flex items-center justify-between gap-3">
        <strong class="text-[13px] text-ink">提醒</strong>
        <label class="flex cursor-pointer items-center gap-1.5 text-xs text-muted">
          只看我的
          <NSwitch v-model:value="onlyMine" size="small" @update:value="load" />
        </label>
      </div>
      <div class="mt-2 flex flex-wrap gap-x-3 gap-y-1 text-xs text-muted">
        <span :class="summary.overdue ? 'font-medium text-danger' : ''">超期 {{ summary.overdue }}</span>
        <span :class="summary.due_today ? 'font-medium text-warn' : ''">今日 {{ summary.due_today }}</span>
        <span>即将到期 {{ summary.due_soon }}</span>
        <span>停滞 {{ summary.stale }}</span>
      </div>
    </div>

    <NSpin :show="loading">
      <p v-if="!items.length" class="m-0 py-10 text-center text-sm text-muted">没有需要关注的记录</p>
      <ul v-else class="m-0 max-h-[360px] list-none overflow-y-auto p-1.5">
        <li v-for="entry in items" :key="`${entry.kind}-${entry.item.id}`">
          <button
            type="button"
            class="flex w-full cursor-pointer items-start gap-2.5 rounded-lg px-2.5 py-2 text-left transition-colors hover:bg-sunken"
            @click="openItem(entry)"
          >
            <span class="mt-0.5 shrink-0 rounded px-1.5 text-[11px] leading-[19px]" :class="LEVEL_STYLE[entry.level]">
              {{ entry.item.code }}
            </span>
            <span class="min-w-0 flex-1">
              <span class="block truncate text-[13px] text-ink">{{ entry.detail }}</span>
              <span class="mt-0.5 block text-xs text-muted">{{ entry.title }}</span>
            </span>
          </button>
        </li>
      </ul>
    </NSpin>
  </NPopover>
</template>
