import { computed, ref, watch } from 'vue'
import { defineStore } from 'pinia'

import { SetupStoreId } from '@/enum'
import { applyCssVariables, createThemeOverrides } from '@/theme'
import { DEFAULT_THEME_SETTING, type ThemeSetting } from '@/theme/settings'
import { localStg } from '@/utils/storage'

/**
 * 主题：色值、圆角、标签栏开关。
 *
 * 设置持久化在 localStorage；改动时同时刷新 Naive UI 的 themeOverrides 和 CSS 变量，
 * 两边始终用同一套值。
 */
export const useThemeStore = defineStore(SetupStoreId.Theme, () => {
  const settings = ref<ThemeSetting>({
    ...DEFAULT_THEME_SETTING,
    ...localStg.getJson<Partial<ThemeSetting>>('theme-settings', {}),
  })

  const themeOverrides = computed(() => createThemeOverrides(settings.value))

  function setThemeColor(color: string) {
    settings.value.themeColor = color
  }

  function setThemeRadius(radius: number) {
    settings.value.themeRadius = radius
  }

  function setTabVisible(visible: boolean) {
    settings.value.tabVisible = visible
  }

  /** 恢复成默认的「清爽蓝白」。 */
  function resetStore() {
    settings.value = { ...DEFAULT_THEME_SETTING }
  }

  watch(
    settings,
    (value) => {
      applyCssVariables(value)
      localStg.setJson('theme-settings', value)
    },
    { deep: true, immediate: true },
  )

  return { settings, themeOverrides, setThemeColor, setThemeRadius, setTabVisible, resetStore }
})
