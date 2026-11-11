declare namespace Api {
  /**
   * namespace ImportTask
   *
   * 资料库 → 导入任务 → 核对草稿 → 生成台账记录。
   */
  namespace ImportTask {
    type Status = 'queued' | 'parsing' | 'awaiting_confirmation' | 'committing' | 'completed' | 'failed';
    type View = 'active' | 'awaiting' | 'completed' | 'failed' | 'all';
    type Sort = 'document_title' | '-document_title' | 'created_at' | '-created_at';

    interface Item {
      id: number;
      item_id?: number | null;
      item_code: string;
      item_title: string;
      created_at: string;
    }

    interface Task {
      id: number;
      batch_id: string;
      status: Status;
      display_status: string;
      document_id?: number | null;
      version_id?: number | null;
      document_title: string;
      version_no: number;
      filename: string;
      file_type: string;
      dept_id: number;
      mode: Api.Document.Mode;
      parse_source?: string | null;
      create_worklogs: boolean;
      project_id?: number | null;
      project?: Api.Project.ListItem | null;
      assignee_id?: number | null;
      assignee?: Api.User.Brief | null;
      requested_by?: number | null;
      requester?: Api.User.Brief | null;
      entry_count: number;
      warning_count: number;
      created_count: number;
      worklog_count: number;
      attachment_count: number;
      warnings: string[];
      error?: string | null;
      started_at?: string | null;
      finished_at?: string | null;
      created_at: string;
      updated_at: string;
    }

    interface Detail extends Task {
      draft?: Api.Document.ParseResult | null;
      items: Item[];
    }

    interface Stats {
      total: number;
      running: number;
      awaiting: number;
      completed: number;
      failed: number;
    }

    interface Filters {
      view?: View;
      keyword?: string;
      project_id?: number | null;
      batch_id?: string;
      sort?: Sort;
      page?: number;
      pageSize?: number;
    }

    interface CreatePayload {
      version_ids: number[];
      mode?: Api.Document.Mode;
      project_id?: number | null;
      assignee_id?: number | null;
      create_worklogs?: boolean;
    }

    interface BatchCreateResult {
      batch_id: string;
      tasks: Task[];
      errors: string[];
    }

    interface CommitPayload {
      project_id?: number | null;
      assignee_id?: number | null;
      create_worklogs?: boolean;
      entries: Api.Document.CommitEntry[];
    }
  }
}
