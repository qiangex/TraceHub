import { computed } from 'vue'
import { defineStore } from 'pinia'
import type { RouteRecordRaw } from 'vue-router'

import { SetupStoreId } from '@/enum'
import { layoutRoutes } from '@/router/routes'

import { useAuthStore } from '../auth'

export interface MenuItem {
  /** 路由路径，同时作为菜单 key 和跳转目标 */
  key: string
  title: string
  icon?: string
  children?: MenuItem[]
}

function joinPath(parentPath: string, path: string): string {
  if (path.startsWith('/')) return path
  return `${parentPath}/${path}`.replace(/\/{2,}/g, '/')
}

/**
 * 由路由表生成菜单树。
 *
 * 规则很简单：hideInMenu 的跳过，有 children 的当分组，其余当叶子；
 * meta.roles 用于按角色隐藏（比如成员管理只给管理员）。
 */
function buildMenus(routes: RouteRecordRaw[], role: string | null, parentPath = ''): MenuItem[] {
  const items: MenuItem[] = []

  routes.forEach((route) => {
    const meta = route.meta ?? {}
    if (meta.hideInMenu) return
    if (meta.roles?.length && role && !meta.roles.includes(role as never)) return

    const fullPath = joinPath(parentPath, route.path)
    const children = route.children ? buildMenus(route.children, role, fullPath) : []

    if (!children.length && !route.component) return

    items.push({
      key: fullPath,
      title: meta.title ?? String(route.name ?? fullPath),
      icon: meta.icon,
      children: children.length ? children : undefined,
    })
  })

  return items
}

/** 菜单树：只读，由路由表和当前角色推导，不额外维护一份菜单配置。 */
export const useRouteStore = defineStore(SetupStoreId.Route, () => {
  const authStore = useAuthStore()

  const menus = computed(() => buildMenus(layoutRoutes, authStore.role))

  /** 菜单是推导出来的，重置时什么都不用做，接口保持和别的 store 一致。 */
  function resetStore() {}

  return { menus, resetStore }
})
