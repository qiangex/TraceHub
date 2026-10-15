/** Pinia store 的 ID 集中声明，避免各处散落字符串。 */
export enum SetupStoreId {
  App = 'app-store',
  Auth = 'auth-store',
  Meta = 'meta-store',
  Route = 'route-store',
  Tab = 'tab-store',
  Theme = 'theme-store',
}

/** 记录台账左侧的快捷视图。 */
export enum LedgerView {
  All = 'all',
  Mine = 'mine',
  Overdue = 'overdue',
  Trash = 'trash',
}
