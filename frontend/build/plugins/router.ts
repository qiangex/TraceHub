import type { RouteMeta } from 'vue-router';
import type { RouteKey } from '@elegant-router/types';
import ElegantVueRouter from '@elegant-router/vue/vite';

/**
 * 业务菜单的图标与排序。
 *
 * elegant-router 扫描 src/views 生成路由，标题和 i18n key 自动生成，
 * 但"图标 / 排序 / 是否显示在菜单里"这类信息框架推不出来，在这里集中声明。
 * 新增页面时：先建 src/views/<路由名>/index.vue，再补一张表里的条目。
 */
const businessRouteMeta: Partial<Record<RouteKey, Omit<RouteMeta, 'title'>>> = {
  inbox: { icon: 'mdi:clipboard-text-clock-outline', order: 1 },
  ledger: { icon: 'mdi:format-list-bulleted-square', order: 2 },
  board: { icon: 'mdi:view-column-outline', order: 3 },
  qa: { icon: 'mdi:comment-question-outline', order: 4 },
  reports: { icon: 'mdi:file-chart-outline', order: 5 },
  projects: { icon: 'mdi:folder-multiple-outline', order: 6 },
  settings: { icon: 'mdi:cog-outline', order: 7 },
  settings_tag: { order: 1 },
  settings_user: { order: 2 },
  settings_ai: { order: 3 },
  // 记录详情从台账点进来，不占菜单位置；进入后让"记录台账"保持选中。
  // 文件是 views/item/[id].vue，框架按"目录名即路由名"生成 item + /item/:id，
  // 所以这里给 item 挂 hideInMenu，别再拆一个 detail 目录，否则会多出一层点不动的分组。
  item: { hideInMenu: true, activeMenu: 'ledger' }
};

export function setupElegantRouter() {
  return ElegantVueRouter({
    layouts: {
      base: 'src/layouts/base-layout/index.vue',
      blank: 'src/layouts/blank-layout/index.vue'
    },
    routePathTransformer(routeName, routePath) {
      const key = routeName as RouteKey;

      if (key === 'login') {
        const modules: UnionKey.LoginModule[] = ['pwd-login'];

        const moduleReg = modules.join('|');

        return `/login/:module(${moduleReg})?`;
      }

      return routePath;
    },
    onRouteMetaGen(routeName) {
      const key = routeName as RouteKey;

      const constantRoutes: RouteKey[] = ['login', '403', '404', '500'];

      const meta: Partial<RouteMeta> = {
        title: key,
        i18nKey: `route.${key}` as App.I18n.I18nKey,
        ...businessRouteMeta[key]
      };

      if (constantRoutes.includes(key)) {
        meta.constant = true;
      }

      return meta;
    }
  });
}
