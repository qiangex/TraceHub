import type { Component } from 'vue'
import { ClipboardList, FolderKanban, ListChecks, Settings } from 'lucide-vue-next'

/**
 * 菜单图标登记表。
 *
 * 路由 meta.icon 只写名字，图标组件在这里统一登记：
 * 这样路由配置不依赖具体图标库，换图标库只改这一个文件。
 */
export const MENU_ICONS: Record<string, Component> = {
  inbox: ClipboardList,
  records: ListChecks,
  projects: FolderKanban,
  settings: Settings,
}
