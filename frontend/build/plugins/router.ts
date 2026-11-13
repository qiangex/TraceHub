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
 * 顺序按实际工作流排：入口（今日行动）→ 检索 → 台账（收集整理）→ 资料库 → 运维档案 → 汇总（上报）→ 系统管理。
 * 目录即分组：`views/ledger/items/index.vue` 得到路由名 `ledger_items`，
 * 分组目录（ledger / library / summary / system 本身）不放 index.vue，只作为父菜单。
 */
const businessRouteMeta: Partial<Record<RouteKey, Omit<RouteMeta, 'title'>>> = {
  // 入口：进来先分诊今天要推进的记录
  inbox: { icon: 'mdi:timeline-clock-outline', order: 1 },

  // 检索紧跟在今日行动之后，作为跨记录的快速入口。
  search: { icon: 'mdi:file-search-outline', order: 2 },

  // 台账：收集与整理
  ledger: { icon: 'mdi:archive-arrow-down-outline', order: 3 },
  // 组内按"先主数据、后业务数据"排：先有项目，记录才有归属
  ledger_projects: { icon: 'mdi:briefcase-variant-outline', order: 1 },
  ledger_items: { icon: 'mdi:notebook-edit-outline', order: 2 },
  ledger_board: { icon: 'mdi:view-column-outline', order: 3 },

  // 资料库：文档与导入任务
  library: { icon: 'mdi:bookshelf', order: 4 },
  library_documents: { icon: 'mdi:file-document-multiple-outline', order: 1 },
  library_imports: { icon: 'mdi:file-import-outline', order: 2 },

  // 运维档案：被运维单位的服务器、程序、数据库与责任记录
  ops: { icon: 'mdi:shield-lock-outline', order: 5 },
  ops_units: { icon: 'mdi:database-outline', order: 1 },

  // 汇总：对外上报
  summary: { icon: 'mdi:chart-box-outline', order: 6 },
  summary_worklogs: { icon: 'mdi:clock-edit-outline', order: 1 },
  summary_reports: { icon: 'mdi:calendar-week-outline', order: 2 },

  // 系统管理
  sys: { icon: 'mdi:application-cog-outline', order: 7 },
  sys_dept: { icon: 'mdi:sitemap-outline', order: 1 },
  sys_user: { icon: 'mdi:account-multiple-outline', order: 2 },
  sys_role: { icon: 'mdi:shield-account-outline', order: 3 },
  sys_menu: { icon: 'mdi:file-tree-outline', order: 4 },
  sys_tag: { icon: 'mdi:tag-outline', order: 5 },
  sys_ai: { icon: 'mdi:head-cog-outline', order: 6 },
  sys_ai_models: { icon: 'mdi:head-cog-outline', order: 1 },
  sys_ai_logs: { icon: 'mdi:chart-timeline-variant', order: 2 },

  // 资料详情从资料库列表进入，菜单仍停在“资料文档”。
  library_document: {
    hideInMenu: true,
    activeMenu: 'library_documents',
    singleTab: true,
    menuKeys: ['library_documents', 'ledger_items', 'search', 'ledger_board']
  },
  // 记录详情从台账点进来，不占菜单位置；进入后让“记录台账”保持选中。
  ledger_item: {
    hideInMenu: true,
    activeMenu: 'ledger_items',
    singleTab: true,
    menuKeys: [
      'inbox',
      'ledger_items',
      'search',
      'ledger_board',
      'library_documents',
      'library_imports',
      'summary_worklogs'
    ]
  },
  // 运维单位详情从档案列表进入，菜单仍停在“运维档案”。
  ops_unit: {
    hideInMenu: true,
    activeMenu: 'ops_units',
    singleTab: true,
    menuKeys: ['ops_units']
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

      // 详情页用单数资源名，对外 URL 归到所属资源集合下，例如 /ledger/items/:id。
      if (key === 'ledger_item') {
        return '/ledger/items/:id';
      }

      if (key === 'library_document') {
        return '/library/documents/:id';
      }

      if (key === 'ops_unit') {
        return '/ops/units/:id';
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
        meta.hideInMenu = true;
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
