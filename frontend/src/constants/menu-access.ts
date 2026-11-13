/** Menus that expose ledger item data. */
export const BUSINESS_MENU_KEYS = [
  'inbox',
  'ledger_projects',
  'ledger_items',
  'library_documents',
  'library_imports',
  'search',
  'ledger_board',
  'summary_reports',
  'summary_worklogs'
];

/** Menus whose pages can open an item detail and therefore consume reminders. */
export const ITEM_READ_MENU_KEYS = [
  'inbox',
  'ledger_items',
  'search',
  'ledger_board',
  'summary_worklogs'
];

/** Menus that allow creating or changing items from global entry points. */
export const ITEM_WRITE_MENU_KEYS = ['inbox', 'ledger_items', 'ledger_board'];

/** Menus that can maintain library files and item-to-document evidence links. */
export const LIBRARY_WRITE_MENU_KEYS = [
  'inbox',
  'ledger_items',
  'ledger_board',
  'library_documents',
  'library_imports'
];

/** Menus that expose worklog editing; item search and report pages stay read-only. */
export const WORKLOG_WRITE_MENU_KEYS = [...ITEM_WRITE_MENU_KEYS, 'summary_worklogs'];

/** 运维档案页面入口；服务器、部署、数据库和附件都跟随该菜单授权。 */
export const OPS_MENU_KEYS = ['ops_units'];
