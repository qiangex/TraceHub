<script setup lang="ts">
import { NButton } from 'naive-ui'
import { Plus } from 'lucide-vue-next'

import { useAppStore } from '@/store/modules/app'

import GlobalLogo from '../global-logo/index.vue'
import GlobalMenu from '../global-menu/index.vue'

const appStore = useAppStore()
</script>

<template>
  <div class="flex h-full flex-col bg-sidebar">
    <GlobalLogo :collapsed="appStore.siderCollapse" />

    <div class="min-h-0 flex-1 overflow-y-auto">
      <GlobalMenu :collapsed="appStore.siderCollapse" />
    </div>

    <div class="border-t border-line p-3.5">
      <NButton type="primary" block @click="appStore.openQuickCapture">
        <template #icon><Plus :size="15" /></template>
        <span v-if="!appStore.siderCollapse">快速记录</span>
      </NButton>
    </div>
  </div>
</template>
