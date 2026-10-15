<script setup lang="ts">
import { NConfigProvider, NDialogProvider, NMessageProvider, dateZhCN, zhCN } from 'naive-ui'
import { RouterView } from 'vue-router'

import GlobalApiBinder from '@/components/common/global-api-binder/index.vue'
import { useThemeStore } from '@/store/modules/theme'

const themeStore = useThemeStore()
</script>

<template>
  <NConfigProvider :theme-overrides="themeStore.themeOverrides" :locale="zhCN" :date-locale="dateZhCN">
    <NMessageProvider :max="3" placement="top-right">
      <NDialogProvider>
        <GlobalApiBinder />
        <RouterView />
      </NDialogProvider>
    </NMessageProvider>
  </NConfigProvider>
</template>
