declare namespace Api {
  /**
   * namespace Item
   *
   * backend api module: "items"
   */
  namespace Item {
    type Type = 'requirement' | 'issue' | 'followup';

    type Status = 'pending' | 'in_progress' | 'done' | 'on_hold' | 'wont_do';

    type Priority = 'high' | 'medium' | 'low';

    type LogKind = 'comment' | 'status_change' | 'field_change' | 'system';

    /** 列表行。 */
    interface ListItem {
      id: number;
      code: string;
      type: Type;
      title: string;
      status: Status;
      priority: Priority;
      project_id?: number | null;
      project?: Api.Project.ListItem | null;
      dept_id: number;
      dept_name?: string | null;
      assignee?: Api.User.Brief | null;
      due_date?: string | null;
      /** 估点（计划人天） */
      estimated_days?: number | null;
      tags: Api.Tag.ListItem[];
      last_activity_at: string;
      created_at: string;
      updated_at: string;
    }

    interface FieldChange {
      field: string;
      label: string;
      from?: string | null;
      to?: string | null;
      /** 原值过长时只保留开头，提示用户去详情核对 */
      truncated?: boolean;
    }

    interface LogMeta {
      fields?: string[];
      changes?: FieldChange[];
      batch?: boolean;
      from?: string;
      to?: string;
    }

    /** 跟进记录。 */
    interface Log {
      id: number;
      kind: LogKind;
      body: string;
      meta?: LogMeta | null;
      author?: Api.User.Brief | null;
      occurred_at: string;
    }

    /** 详情 = 列表行 + 正文 + 时间线 + 附件。 */
    interface Detail extends ListItem {
      description?: string | null;
      source?: string | null;
      raw_text?: string | null;
      reporter?: Api.User.Brief | null;
      completed_at?: string | null;
      ai_meta?: Record<string, unknown> | null;
      /** 已报工人天合计 */
      actual_days: number;
      worklog_count: number;
      logs: Log[];
      attachments: Api.Attachment.ListItem[];
    }

    interface CreatePayload {
      title: string;
      type: Type;
      description?: string | null;
      project_id?: number | null;
      dept_id?: number | null;
      source?: string | null;
      raw_text?: string | null;
      reporter_id?: number | null;
      assignee_id?: number | null;
      status?: Status;
      priority?: Priority;
      due_date?: string | null;
      estimated_days?: number | null;
      tag_ids?: number[];
      ai_meta?: Record<string, unknown> | null;
    }

    /** 更新接口不接受 code 与 ai_meta；这两个字段只在新建时由后端写入。 */
    type UpdatePayload = Partial<Omit<CreatePayload, 'ai_meta'>>;

    /** 台账筛选条件，和后端查询参数一一对应。 */
    interface Filters {
      keyword?: string;
      /** 0 表示未归类 */
      project_id?: number | null;
      type?: Type[];
      status?: Status[];
      priority?: Priority[];
      assignee_id?: number | null;
      reporter_id?: number | null;
      tag_id?: number | null;
      due_before?: string | null;
      due_after?: string | null;
      created_after?: string | null;
      created_before?: string | null;
      completed_after?: string | null;
      completed_before?: string | null;
      overdue_only?: boolean;
      stale_only?: boolean;
      /** true 只看回收站里的记录 */
      deleted?: boolean;
      include_deleted?: boolean;
      sort?: string;
      page?: number;
      pageSize?: number;
    }

    interface BatchUpdatePayload {
      ids: number[];
      status?: Status;
      project_id?: number;
      assignee_id?: number;
      clear_assignee?: boolean;
      add_tag_ids?: number[];
      remove_tag_ids?: number[];
    }

    interface BatchResult {
      updated: number;
      missing: number[];
    }

    interface BatchDeletePayload {
      ids: number[];
    }

    interface BatchDeleteResult {
      deleted: number;
      missing: number[];
    }

    interface PurgePayload {
      ids: number[];
      purge_all?: boolean;
    }

    interface PurgeResult {
      purged: number;
      missing: number[];
    }

    interface BoardColumn {
      key: string;
      label: string;
      total: number;
      items: ListItem[];
    }

    /** 查重命中：一条可能的重复记录 + 相似度。 */
    interface SimilarHit {
      item: ListItem;
      score: number;
    }
  }
}
