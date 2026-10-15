import type { RouteRecordRaw } from 'vue-router'

/**
 * 布局内的业务路由。
 *
 * 这是菜单的唯一来源：侧边栏、标签页标题、页面标题都读这里的 meta，
 * 因此"加了页面忘了加菜单"这类问题不会发生。
 *
 * 注意：只做分组的父路由不写 component（vue-router 官方支持的用法），
 * 子路由直接渲染到布局的 router-view 里。
 */
export const layoutRoutes: RouteRecordRaw[] = [
  {
    path: 'inbox',
    name: 'inbox',
    component: () => import('@/views/inbox/index.vue'),
    meta: { title: '待办中心', icon: 'inbox', order: 1, keepAlive: true },
  },
  {
    path: 'records',
    meta: { title: '记录管理', icon: 'records', order: 2 },
    children: [
      {
        path: '/items',
        name: 'ledger',
        component: () => import('@/views/ledger/index.vue'),
        meta: { title: '记录台账', order: 1, keepAlive: true },
      },
      {
        path: '/board',
        name: 'board',
        component: () => import('@/views/board/index.vue'),
        meta: { title: '项目看板', order: 2, keepAlive: true },
      },
      {
        path: '/ask',
        name: 'ask',
        component: () => import('@/views/qa/index.vue'),
        meta: { title: '智能问答', order: 3 },
      },
      {
        path: '/reports',
        name: 'reports',
        component: () => import('@/views/reports/index.vue'),
        meta: { title: '周报汇总', order: 4 },
      },
      {
        path: '/items/:id',
        name: 'item-detail',
        component: () => import('@/views/item-detail/index.vue'),
        meta: { title: '记录详情', hideInMenu: true, activeMenu: '/items' },
      },
    ],
  },
  {
    path: 'projects',
    name: 'projects',
    component: () => import('@/views/projects/index.vue'),
    meta: { title: '项目管理', icon: 'projects', order: 3, keepAlive: true },
  },
  {
    path: 'settings',
    meta: { title: '系统设置', icon: 'settings', order: 4 },
    children: [
      {
        path: '/settings/tags',
        name: 'settings-tags',
        component: () => import('@/views/settings/index.vue'),
        meta: { title: '标签管理', order: 1 },
      },
      {
        path: '/settings/users',
        name: 'settings-users',
        component: () => import('@/views/settings/index.vue'),
        meta: { title: '成员管理', order: 2, roles: ['admin'] },
      },
      {
        path: '/settings/ai',
        name: 'settings-ai',
        component: () => import('@/views/settings/index.vue'),
        meta: { title: 'AI 能力', order: 3 },
      },
    ],
  },
]

/** 布局路由：所有业务页面都挂在它下面。 */
export const rootRoute: RouteRecordRaw = {
  path: '/',
  name: 'root',
  component: () => import('@/layouts/base-layout/index.vue'),
  redirect: '/inbox',
  children: [
    { path: '/settings', redirect: '/settings/tags' },
    ...layoutRoutes,
  ],
}

/** 兜底：未知地址落到 404，而不是静默跳回首页。 */
export const fallbackRoute: RouteRecordRaw = {
  path: '/:pathMatch(.*)*',
  name: 'fallback',
  redirect: '/404',
}
