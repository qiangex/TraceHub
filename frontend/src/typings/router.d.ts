import 'vue-router'

import type { UserRole } from '@/typings/api'

declare module 'vue-router' {
  interface RouteMeta {
    /** 菜单、标签页、文档标题统一用这个字段 */
    title?: string
    /** 菜单图标名，在 layouts/modules/global-menu/icon-map.ts 登记 */
    icon?: string
    /** 同级菜单排序，升序 */
    order?: number
    /** 不在侧边栏出现（详情页、登录页等） */
    hideInMenu?: boolean
    /** 免登录访问 */
    constant?: boolean
    /** 侧边栏高亮到这个路径：详情页高亮台账 */
    activeMenu?: string
    /** 页面缓存（keep-alive） */
    keepAlive?: boolean
    /** 限制可访问角色；不写则所有登录用户可访问 */
    roles?: UserRole[]
  }
}

export {}
