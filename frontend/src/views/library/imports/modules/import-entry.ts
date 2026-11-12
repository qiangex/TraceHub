export interface EditableImportEntry extends Api.LibraryImport.ParsedEntry {
  /** 客户端行号，只用于表格选中 */
  key: number;
  /** 顺带报一笔工时，默认取条目自带的人天 */
  work_days: number | null;
}

export type EditableImportEntryPatch = Partial<
  Pick<
    EditableImportEntry,
    'title' | 'type' | 'status' | 'priority' | 'estimated_days' | 'work_days' | 'due_date'
  >
>;

export interface ImportEntrySummary {
  checkedEntries: EditableImportEntry[];
  checkedCount: number;
  warningCount: number;
  selectedWarningCount: number;
  selectedImageCount: number;
  selectedWorklogCount: number;
  imageCount: number;
}

export function summarizeImportEntries(
  entries: readonly EditableImportEntry[],
  checkedKeys: readonly number[]
): ImportEntrySummary {
  const checkedKeySet = new Set(checkedKeys);
  const checkedEntries = entries.filter(entry => checkedKeySet.has(entry.key));

  return {
    checkedEntries,
    checkedCount: checkedEntries.length,
    warningCount: entries.filter(entry => Boolean(entry.warning)).length,
    selectedWarningCount: checkedEntries.filter(entry => Boolean(entry.warning)).length,
    selectedImageCount: checkedEntries.reduce((total, entry) => total + entry.images.length, 0),
    selectedWorklogCount: checkedEntries.filter(entry => Boolean(entry.work_days && entry.work_days > 0))
      .length,
    imageCount: entries.reduce((total, entry) => total + entry.images.length, 0)
  };
}
