/** Menus that expose business record data. */
export const BUSINESS_MENU_KEYS = [
  'inbox',
  'records_projects',
  'records_ledger',
  'records_library',
  'records_imports',
  'search',
  'records_board',
  'summary_reports',
  'summary_worklogs',
  'repositories_manage',
  'repositories_commits',
  'repositories_status'
];

/** Menus whose pages can open a record detail and therefore consume reminders. */
export const RECORD_READ_MENU_KEYS = [
  'inbox',
  'records_ledger',
  'search',
  'records_board',
  'summary_worklogs'
];

/** Menus that allow creating or changing records from global entry points. */
export const RECORD_WRITE_MENU_KEYS = ['inbox', 'records_ledger', 'records_board'];

/** Menus that can maintain library files and record-to-document evidence links. */
export const LIBRARY_WRITE_MENU_KEYS = [
  'inbox',
  'records_ledger',
  'records_board',
  'records_library',
  'records_imports'
];

/** Menus that expose worklog editing; record search and report pages stay read-only. */
export const WORKLOG_WRITE_MENU_KEYS = [...RECORD_WRITE_MENU_KEYS, 'summary_worklogs'];
