import type { App } from 'vue'
import { createRouter, createWebHistory } from 'vue-router'

import { createRouterGuard } from './guard'
import { fallbackRoute, rootRoute } from './routes'
import { builtinRoutes } from './routes/builtin'

export const router = createRouter({
  history: createWebHistory(),
  routes: [...builtinRoutes, rootRoute, fallbackRoute],
  scrollBehavior: () => ({ left: 0, top: 0 }),
})

/** 挂载路由并安装守卫。 */
export function setupRouter(app: App) {
  app.use(router)
  createRouterGuard(router)
}
