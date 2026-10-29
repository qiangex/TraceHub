export interface EditableDocumentEntry extends Api.Document.ParsedEntry {
  /** 客户端行号，只用于表格选中 */
  key: number;
  /** 顺带报一笔工时，默认取条目自带的人天 */
  work_days: number | null;
}

export type EditableDocumentEntryPatch = Partial<
  Pick<
    EditableDocumentEntry,
    'title' | 'type' | 'status' | 'priority' | 'estimated_days' | 'work_days' | 'due_date'
  >
>;
