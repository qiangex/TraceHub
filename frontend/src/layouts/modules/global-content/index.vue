<script setup lang="ts">
import { computed } from 'vue'
import { RouterView } from 'vue-router'

import { useAppStore } from '@/store/modules/app'
import { useTabStore } from '@/store/modules/tab'

const appStore = useAppStore()
const tabStore = useTabStore()

/**
 * 页面容器：负责 keep-alive 和切换动画。
 *
 * 缓存名单由标签栏推导，组件名要和路由 name 一致（各页面的 defineOptions.name），
 * 关掉标签就同时释放了缓存。
 */
const keepAliveNames = computed(() =>
  tabStore.tabs.filter((tab) => tab.keepAlive).map((tab) => tab.name),
)
</script>

<template>
  <main class="min-h-0 flex-1 overflow-y-auto bg-paper">
    <RouterView v-slot="{ Component, route }">
      <Transition name="fade-slide" mode="out-in">
        <KeepAlive v-if="appStore.reloadFlag" :include="keepAliveNames">
          <component :is="Component" :key="String(route.name ?? route.path)" />
        </KeepAlive>
      </Transition>
    </RouterView>
  </main>
</template>
