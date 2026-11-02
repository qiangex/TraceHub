export const LIBRARY_CATEGORIES = [
  { label: '需求文档', value: 'requirement', color: '#2563eb' },
  { label: '设计资料', value: 'design', color: '#0f766e' },
  { label: '会议纪要', value: 'meeting', color: '#b45309' },
  { label: '验收资料', value: 'acceptance', color: '#15803d' },
  { label: '报告', value: 'report', color: '#7c3aed' },
  { label: '其他', value: 'other', color: '#64748b' }
] as const;

export const LIBRARY_RELATION_TYPES = [
  { label: '来源文档', value: 'source', hint: '台账记录由这份资料形成' },
  { label: '依据资料', value: 'evidence', hint: '记录中的要求或结论可在此核对' },
  { label: '相关资料', value: 'related', hint: '补充背景，不直接作为结论依据' }
] as const;

export const LIBRARY_CATEGORY_OPTIONS = LIBRARY_CATEGORIES.map(item => ({
  label: item.label,
  value: item.value
}));

export const LIBRARY_RELATION_OPTIONS = LIBRARY_RELATION_TYPES.map(item => ({
  label: item.label,
  value: item.value
}));

export function libraryCategoryLabel(value: string) {
  return LIBRARY_CATEGORIES.find(item => item.value === value)?.label ?? '其他';
}

export function libraryCategoryColor(value: string) {
  return LIBRARY_CATEGORIES.find(item => item.value === value)?.color ?? '#64748b';
}

export function libraryRelationLabel(value: string) {
  return LIBRARY_RELATION_TYPES.find(item => item.value === value)?.label ?? '相关资料';
}

export function formatFileSize(size: number) {
  if (size < 1024) return `${size} B`;
  if (size < 1024 * 1024) return `${Math.max(1, Math.round(size / 1024))} KB`;
  return `${(size / 1024 / 1024).toFixed(1)} MB`;
}

export function formatLocator(locator?: Record<string, unknown> | null) {
  if (!locator) return '';
  if (locator.page) return `第 ${locator.page} 页`;
  if (locator.sheet) {
    const from = locator.row_from;
    const to = locator.row_to;
    return from && to ? `${locator.sheet} 第 ${from}-${to} 行` : String(locator.sheet);
  }
  if (locator.section) return `章节：${locator.section}`;
  if (locator.imported_from) return `导入自 ${locator.imported_from}`;
  return '';
}
