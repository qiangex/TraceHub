<script setup lang="ts">
import { NDrawer, NDrawerContent } from 'naive-ui'
import { computed, onMounted } from 'vue'

import QuickCapture from '@/components/custom/quick-capture/index.vue'
import { useAppStore } from '@/store/modules/app'
import { useMetaStore } from '@/store/modules/meta'
import { useThemeStore } from '@/store/modules/theme'

import GlobalContent from '../modules/global-content/index.vue'
import GlobalHeader from '../modules/global-header/index.vue'
import GlobalSider from '../modules/global-sider/index.vue'
import GlobalTab from '../modules/global-tab/index.vue'
import ThemeDrawer from '../modules/theme-drawer/index.vue'

defineOptions({ name: 'BaseLayout' })

const appStore = useAppStore()
const themeStore = useThemeStore()
const metaStore = useMetaStore()

const siderWidth = computed(() => (appStore.siderCollapse ? 64 : 220))

// 项目 / 标签 / 成员是全局字典，进布局时预热一次，页面里直接用
onMounted(() => metaStore.load())
</script>

<template>
  <div class="flex h-screen overflow-hidden">
    <aside
      v-if="!appStore.isMobile"
      class="shrink-0 border-r border-line transition-[width] duration-200"
      :style="{ width: `${siderWidth}px` }"
    >
      <GlobalSider />
    </aside>

    <div class="flex min-w-0 flex-1 flex-col">
      <GlobalHeader />
      <GlobalTab v-if="themeStore.settings.tabVisible" />
      <GlobalContent />
    </div>
  </div>

  <!-- 窄屏：侧栏改成抽屉，不挤占内容区 -->
  <NDrawer v-model:show="appStore.mobileMenuVisible" :width="230" placement="left">
    <NDrawerContent :native-scrollbar="false" body-content-style="padding:0">
      <GlobalSider />
    </NDrawerContent>
  </NDrawer>

  <ThemeDrawer />

  <QuickCapture v-model="appStore.quickCaptureVisible" />
</template>
