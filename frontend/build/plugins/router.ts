import type { RouteMeta } from 'vue-router';
import type { RouteKey } from '@elegant-router/types';
import ElegantVueRouter from '@elegant-router/vue/vite';

/**
 * 业务菜单的图标与排序。
 *
 * elegant-router 扫描 src/views 生成路由，标题和 i18n key 自动生成，
 * 但"图标 / 排序 / 是否显示在菜单里"这类信息框架推不出来，在这里集中声明。
 * 新增页面时：先建 src/views/<路由名>/index.vue，再补一张表里的条目。
 *
 * 顺序按实际工作流排：入口（今日行动）→ 记录（收集整理）→ 汇总（上报）→ 系统管理。
 * 目录即分组：`views/records/ledger/index.vue` 得到路由名 `records_ledger`，
 * 分组目录（records / summary / system 本身）不放 index.vue，只作为父菜单。
 */
const businessRouteMeta: Partial<Record<RouteKey, Omit<RouteMeta, 'title'>>> = {
  // 入口：进来先分诊今天要推进的记录
  inbox: { icon: 'mdi:timeline-clock-outline', order: 1 },

  // 检索紧跟在今日行动之后，作为跨记录的快速入口。
  search: { icon: 'mdi:file-search-outline', order: 2 },

  // 记录：收集与整理
  records: { icon: 'mdi:archive-arrow-down-outline', order: 3 },
  // 组内按"先主数据、后业务数据"排：先有项目，记录才有归属
  records_projects: { icon: 'mdi:briefcase-variant-outline', order: 1 },
  records_ledger: { icon: 'mdi:notebook-edit-outline', order: 2 },
  records_board: { icon: 'mdi:view-column-outline', order: 3 },
  records_library: { icon: 'mdi:bookshelf', order: 4 },

  // 汇总：对外上报
  summary: { icon: 'mdi:chart-box-outline', order: 4 },
  summary_reports: { icon: 'mdi:calendar-week-outline', order: 1 },
  summary_worklogs: { icon: 'mdi:clock-edit-outline', order: 2 },

  // 代码仓库是独立的研发过程入口，放在报表之后、系统管理之前
  repositories: { icon: 'mdi:source-repository', order: 5 },
  repositories_manage: { icon: 'mdi:source-repository-multiple', order: 1 },
  repositories_commits: { icon: 'mdi:source-commit', order: 2 },
  repositories_status: { icon: 'mdi:sync', order: 3 },

  // 系统管理
  sys: { icon: 'mdi:application-cog-outline', order: 6 },
  sys_dept: { icon: 'mdi:sitemap-outline', order: 1 },
  sys_user: { icon: 'mdi:account-multiple-outline', order: 2 },
  sys_role: { icon: 'mdi:shield-account-outline', order: 3 },
  sys_menu: { icon: 'mdi:file-tree-outline', order: 4 },
  sys_tag: { icon: 'mdi:tag-outline', order: 5 },
  sys_ai: { icon: 'mdi:head-cog-outline', order: 6 },
  sys_ai_models: { icon: 'mdi:head-cog-outline', order: 1 },
  sys_ai_logs: { icon: 'mdi:chart-timeline-variant', order: 2 },

  // 文档导入是偶发操作，不占一级菜单：入口在「记录台账」的工具栏，
  // 进来之后左侧菜单仍然停在"记录台账"上（和详情页一个用法）。
  documents: { hideInMenu: true, activeMenu: 'records_ledger' },
  // 资料详情从资料库列表进入，菜单仍停在“资料库”。
  library: {
    hideInMenu: true,
    activeMenu: 'records_library',
    singleTab: true,
    menuKeys: ['records_library', 'records_ledger', 'search', 'records_board']
  },
  // 记录详情从台账点进来，不占菜单位置；进入后让"记录台账"保持选中。
  // 文件是 views/item/[id].vue，框架按"目录名即路由名"生成 item + /item/:id，
  // 所以这里给 item 挂 hideInMenu，别再拆一个 detail 目录，否则会多出一层点不动的分组。
  item: {
    hideInMenu: true,
    activeMenu: 'records_ledger',
    singleTab: true,
    menuKeys: ['inbox', 'records_ledger', 'search', 'records_board', 'records_library', 'summary_worklogs']
  }
};

export function setupElegantRouter() {
  return ElegantVueRouter({
    layouts: {
      base: 'src/layouts/base-layout/index.vue',
      blank: 'src/layouts/blank-layout/index.vue'
    },
    routeNameTransformer(routeName) {
      return routeName.replace(/^system(?=_|$)/, 'sys');
    },
    routePathTransformer(routeName, routePath) {
      const key = routeName as RouteKey;

      if (key === 'login') {
        const modules: UnionKey.LoginModule[] = ['pwd-login'];

        const moduleReg = modules.join('|');

        return `/login/:module(${moduleReg})?`;
      }

      // Route keys are shortened to sys_*, while the public URL stays under /system.
      if (routePath === '/sys' || routePath.startsWith('/sys/')) {
        return routePath.replace(/^\/sys(?=\/|$)/, '/system');
      }

      return routePath;
    },
    onRouteMetaGen(routeName) {
      const key = routeName as RouteKey;

      const constantRoutes: RouteKey[] = ['login', '403', '404', '500', 'iframe-page'];

      const meta: Partial<RouteMeta> = {
        title: key,
        i18nKey: `route.${key}` as App.I18n.I18nKey,
        ...businessRouteMeta[key]
      };

      if (constantRoutes.includes(key)) {
        meta.constant = true;
      }

      // Visible pages use their own route key. Hidden detail pages inherit the
      // menu they belong to, so direct access is protected by that menu grant.
      const menuKey = meta.activeMenu ?? (!meta.constant && !meta.hideInMenu ? key : null);

      if (menuKey) {
        meta.menuKey = menuKey;
      }

      return meta;
    }
  });
}
