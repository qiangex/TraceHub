import { watch } from 'vue'
import { breakpointsTailwind, useBreakpoints } from '@vueuse/core'
import { defineStore } from 'pinia'

import { SetupStoreId } from '@/enum'
import { useBoolean } from '@/hooks/common/use-boolean'

/** 布局与界面状态：侧栏折叠、移动端、页面刷新、主题抽屉。 */
export const useAppStore = defineStore(SetupStoreId.App, () => {
  const breakpoints = useBreakpoints(breakpointsTailwind)
  const isMobile = breakpoints.smaller('lg')

  const { bool: siderCollapse, setBool: setSiderCollapse, toggle: toggleSiderCollapse } = useBoolean(false)
  const { bool: reloadFlag, setBool: setReloadFlag } = useBoolean(true)
  const { bool: themeDrawerVisible, setTrue: openThemeDrawer, setFalse: closeThemeDrawer } = useBoolean()
  const { bool: quickCaptureVisible, setTrue: openQuickCapture, setFalse: closeQuickCapture } = useBoolean()
  const { bool: mobileMenuVisible, setTrue: openMobileMenu, setFalse: closeMobileMenu } = useBoolean()

  /** 切到窄屏自动收起侧栏，避免遮挡内容 */
  watch(
    isMobile,
    (value) => {
      if (value) setSiderCollapse(true)
    },
    { immediate: true },
  )

  /** 局部刷新当前页：标签栏的"刷新"和 keep-alive 重建都走它 */
  async function reloadPage(duration = 120) {
    setReloadFlag(false)
    await new Promise((resolve) => {
      window.setTimeout(resolve, duration)
    })
    setReloadFlag(true)
  }

  /** 登出时收掉临时弹层；侧栏折叠这类布局偏好不属于登录态，保留。 */
  function resetStore() {
    closeThemeDrawer()
    closeQuickCapture()
    closeMobileMenu()
  }

  return {
    isMobile,
    siderCollapse,
    setSiderCollapse,
    toggleSiderCollapse,
    reloadFlag,
    reloadPage,
    themeDrawerVisible,
    openThemeDrawer,
    closeThemeDrawer,
    quickCaptureVisible,
    openQuickCapture,
    closeQuickCapture,
    mobileMenuVisible,
    openMobileMenu,
    closeMobileMenu,
    resetStore,
  }
})
