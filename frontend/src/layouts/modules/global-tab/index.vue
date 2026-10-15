<script setup lang="ts">
import { NDropdown, NIcon } from 'naive-ui'
import { MoreHorizontal, X } from 'lucide-vue-next'
import { computed, nextTick, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { useAppStore } from '@/store/modules/app'
import { useTabStore } from '@/store/modules/tab'

const route = useRoute()
const router = useRouter()
const appStore = useAppStore()
const tabStore = useTabStore()

const showActions = ref(false)
const actionsX = ref(0)
const actionsY = ref(0)

const actions = [
  { label: '刷新当前', key: 'reload' },
  { label: '关闭当前', key: 'close-current' },
  { label: '关闭其他', key: 'close-others' },
  { label: '关闭全部', key: 'close-all' },
]

const activeName = computed(() => String(route.name ?? route.path))

async function openActions(event: MouseEvent) {
  event.preventDefault()
  actionsX.value = event.clientX - 120
  actionsY.value = event.clientY + 6
  await nextTick()
  showActions.value = true
}

function goHome() {
  router.push('/inbox')
}

function handleAction(key: string) {
  showActions.value = false

  if (key === 'reload') {
    appStore.reloadPage()
    return
  }

  if (key === 'close-current') {
    const next = tabStore.removeTab(activeName.value)
    if (!next) goHome()
    else router.push(next.path)
    return
  }

  if (key === 'close-others') {
    tabStore.closeOthers(activeName.value)
    return
  }

  tabStore.closeAll()
  goHome()
}

function closeTab(name: string) {
  const next = tabStore.removeTab(name)
  if (!next) {
    if (!tabStore.tabs.length) goHome()
    return
  }
  router.push(next.path)
}
</script>

<template>
  <div class="flex h-11 shrink-0 items-center gap-1 border-b border-line bg-panel px-3">
    <div class="flex min-w-0 flex-1 items-center gap-1 overflow-x-auto">
      <button
        v-for="tab in tabStore.tabs"
        :key="tab.name"
        type="button"
        class="group flex h-7 shrink-0 cursor-pointer items-center gap-1.5 rounded-[var(--radius-base)] border px-2.5 text-[13px] transition-colors"
        :class="
          tab.name === activeName
            ? 'border-accent bg-accent-soft text-accent'
            : 'border-transparent text-muted hover:bg-sunken hover:text-ink'
        "
        @click="router.push(tab.path)"
        @contextmenu="openActions"
      >
        <span class="max-w-[140px] truncate">{{ tab.title }}</span>
        <NIcon
          v-if="tabStore.tabs.length > 1"
          size="12"
          class="opacity-0 transition-opacity group-hover:opacity-100"
          @click.stop="closeTab(tab.name)"
        >
          <X />
        </NIcon>
      </button>
    </div>

    <button
      type="button"
      class="grid size-7 shrink-0 cursor-pointer place-items-center rounded-[var(--radius-base)] text-muted hover:bg-sunken hover:text-ink"
      @click="openActions($event as MouseEvent)"
    >
      <NIcon size="16"><MoreHorizontal /></NIcon>
    </button>

    <NDropdown
      v-model:show="showActions"
      trigger="manual"
      placement="bottom-end"
      :options="actions"
      :x="actionsX"
      :y="actionsY"
      @select="handleAction"
    >
      <span />
    </NDropdown>
  </div>
</template>
