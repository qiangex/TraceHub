import type { RouteRecordRaw } from 'vue-router'

/** 免登录、也不进菜单的路由。 */
export const builtinRoutes: RouteRecordRaw[] = [
  {
    path: '/login',
    name: 'login',
    component: () => import('@/views/_builtin/login/index.vue'),
    meta: { title: '登录', constant: true, hideInMenu: true },
  },
  {
    path: '/404',
    name: 'not-found',
    component: () => import('@/views/_builtin/404/index.vue'),
    meta: { title: '页面不存在', constant: true, hideInMenu: true },
  },
]
