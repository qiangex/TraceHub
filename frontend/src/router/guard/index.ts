import type { Router } from 'vue-router'
import NProgress from 'nprogress'

import { useAuthStore } from '@/store/modules/auth'
import { useTabStore } from '@/store/modules/tab'

NProgress.configure({ showSpinner: false })

const APP_TITLE = 'TraceHub · 需求与整改台账'

/**
 * 路由守卫：登录校验、用户信息补拉、角色校验、页面标题、标签页登记。
 * 都放在这一处，页面组件里不再关心这些。
 */
export function createRouterGuard(router: Router) {
  router.beforeEach(async (to) => {
    NProgress.start()
    const authStore = useAuthStore()

    if (to.meta.constant) {
      // 已经登录还去登录页，直接回首页
      if (to.name === 'login' && authStore.isLogin) return { name: 'inbox' }
      return true
    }

    if (!authStore.isLogin) {
      return { name: 'login', query: { redirect: to.fullPath } }
    }

    // 首次进入或刷新页面：补一次用户信息，菜单和按钮权限都依赖它
    if (!authStore.userInfo) {
      const user = await authStore.loadUserInfo()
      if (!user) return { name: 'login', query: { redirect: to.fullPath } }
    }

    const roles = to.meta.roles
    if (roles?.length && authStore.role && !roles.includes(authStore.role)) {
      return { name: 'inbox' }
    }

    return true
  })

  router.afterEach((to) => {
    document.title = to.meta.title ? `${to.meta.title} · TraceHub` : APP_TITLE
    useTabStore().addTab(to)
    NProgress.done()
  })

  router.onError(() => {
    NProgress.done()
  })
}
