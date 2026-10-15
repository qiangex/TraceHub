import { ref } from 'vue'
import { defineStore } from 'pinia'
import type { RouteLocationNormalizedLoaded } from 'vue-router'

import { SetupStoreId } from '@/enum'

export interface TabItem {
  /** 路由 name，也是 keep-alive 的匹配依据 */
  name: string
  title: string
  path: string
  keepAlive: boolean
}

/**
 * 多标签页。
 *
 * 只保留当前会话，不做持久化：标签指向的是路由，路由重构后持久化的旧标签会变成死链，
 * 每次进来从当前路由重建更省心。
 */
export const useTabStore = defineStore(SetupStoreId.Tab, () => {
  const tabs = ref<TabItem[]>([])
  const activeName = ref('')

  function addTab(route: RouteLocationNormalizedLoaded) {
    // 详情页和登录页不进标签栏
    if (route.meta.hideInMenu || route.meta.constant) return

    const name = String(route.name ?? route.path)
    activeName.value = name

    const existed = tabs.value.find((tab) => tab.name === name)
    if (existed) {
      // 同一条路由换了查询条件（比如台账切到回收站视图），同步一下最新地址
      existed.path = route.fullPath
      return
    }

    tabs.value.push({
      name,
      title: route.meta.title ?? name,
      path: route.fullPath,
      keepAlive: Boolean(route.meta.keepAlive),
    })
  }

  /** 关闭标签，返回需要跳转过去的那一个（关闭的不是当前页时返回 null）。 */
  function removeTab(name: string): TabItem | null {
    const index = tabs.value.findIndex((tab) => tab.name === name)
    if (index < 0) return null

    tabs.value.splice(index, 1)
    if (activeName.value !== name) return null

    const next = tabs.value[index] ?? tabs.value[index - 1] ?? null
    activeName.value = next?.name ?? ''
    return next
  }

  function closeOthers(name: string) {
    tabs.value = tabs.value.filter((tab) => tab.name === name)
    activeName.value = name
  }

  function closeAll() {
    tabs.value = []
    activeName.value = ''
  }

  function resetStore() {
    closeAll()
  }

  return { tabs, activeName, addTab, removeTab, closeOthers, closeAll, resetStore }
})
