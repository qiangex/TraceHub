<script setup lang="ts">
import { NAvatar, NButton, NDropdown, NIcon, NInput } from 'naive-ui'
import { Menu, PanelLeftClose, PanelLeftOpen, Palette, Search } from 'lucide-vue-next'
import { computed, ref } from 'vue'
import { useRouter } from 'vue-router'

import ReminderBell from '@/components/custom/reminder-bell/index.vue'
import { useAppStore } from '@/store/modules/app'
import { useAuthStore } from '@/store/modules/auth'
import type { UserRole } from '@/typings/api'
import { message } from '@/utils/feedback'

import GlobalBreadcrumb from '../global-breadcrumb/index.vue'

const router = useRouter()
const appStore = useAppStore()
const authStore = useAuthStore()

const keyword = ref('')

const ROLE_LABELS: Record<UserRole, string> = {
  admin: '管理员',
  member: '成员',
  viewer: '只读',
}

const userOptions = computed(() => [
  { label: '主题外观', key: 'theme' },
  { label: '退出登录', key: 'logout' },
])

function submitSearch() {
  const q = keyword.value.trim()
  if (!q) return
  router.push({ name: 'ledger', query: { q } })
}

function handleUserSelect(key: string) {
  if (key === 'theme') {
    appStore.openThemeDrawer()
    return
  }
  if (key === 'logout') {
    authStore.resetStore()
    message()?.success('已退出登录')
    router.push({ name: 'login' })
  }
}
</script>

<template>
  <header class="flex h-14 shrink-0 items-center gap-3 border-b border-line bg-panel px-4">
    <NButton v-if="appStore.isMobile" quaternary circle @click="appStore.openMobileMenu">
      <template #icon><NIcon size="18"><Menu /></NIcon></template>
    </NButton>
    <NButton v-else quaternary circle @click="appStore.toggleSiderCollapse">
      <template #icon>
        <NIcon size="17">
          <PanelLeftOpen v-if="appStore.siderCollapse" />
          <PanelLeftClose v-else />
        </NIcon>
      </template>
    </NButton>

    <div class="min-w-0 flex-1">
      <GlobalBreadcrumb />
    </div>

    <div class="flex shrink-0 items-center gap-3">
      <!-- 窄屏上顶栏放不下搜索框，关键词检索用台账左侧的筛选面板 -->
      <div class="hidden w-[170px] md:block lg:w-[240px]">
        <NInput
          v-model:value="keyword"
          style="width: 100%"
          placeholder="搜索标题、描述、原文…（回车）"
          clearable
          @keyup.enter="submitSearch"
        >
          <template #prefix><Search :size="14" /></template>
        </NInput>
      </div>

      <ReminderBell />

      <div class="hidden sm:block">
        <NButton quaternary circle @click="appStore.openThemeDrawer">
          <template #icon><NIcon size="17"><Palette /></NIcon></template>
        </NButton>
      </div>

      <NDropdown :options="userOptions" trigger="click" @select="handleUserSelect">
        <button
          class="flex cursor-pointer items-center gap-2 text-sm whitespace-nowrap text-ink outline-none"
          type="button"
        >
          <NAvatar round :size="26">{{ authStore.userInfo?.display_name?.slice(0, 1) ?? '?' }}</NAvatar>
          <span class="hidden flex-col items-start leading-tight sm:flex">
            <span>{{ authStore.userInfo?.display_name ?? '未登录' }}</span>
            <span class="text-[11px] text-muted">
              {{ authStore.role ? ROLE_LABELS[authStore.role] : '' }}
            </span>
          </span>
        </button>
      </NDropdown>
    </div>
  </header>
</template>
