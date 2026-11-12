declare namespace Api {
  /**
   * namespace LibraryImportTask
   *
   * 资料库 → 导入任务 → 核对草稿 → 生成台账记录。
   */
  namespace LibraryImportTask {
    type Status = 'queued' | 'parsing' | 'awaiting_confirmation' | 'committing' | 'completed' | 'failed';
    type View = 'active' | 'awaiting' | 'completed' | 'failed' | 'all';
    type Sort = 'document_title' | '-document_title' | 'created_at' | '-created_at';

    interface CreatedItem {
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
      mode: Api.LibraryImport.Mode;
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
      draft?: Api.LibraryImport.ParseResult | null;
      items: CreatedItem[];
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
      mode?: Api.LibraryImport.Mode;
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
      entries: Api.LibraryImport.CommitEntry[];
    }
  }

  /**
   * namespace LibraryImport
   *
   * 资料导入：解析上传文件生成记录草稿，核对后入库。
   */
  namespace LibraryImport {
    /** auto 先规则、切不动再用大模型；rule 只用规则；ai 直接用大模型 */
    type Mode = 'auto' | 'rule' | 'ai';

    /** 解析出来的一条草稿，字段和记录表单对齐，预览表格里可以直接改。 */
    interface ParsedImage {
      key: string;
      filename: string;
      content_type?: string | null;
      size: number;
    }

    interface ParsedEntry {
      title: string;
      type: Api.Item.Type;
      description?: string | null;
      source?: string | null;
      raw_text?: string | null;
      status: Api.Item.Status;
      priority: Api.Item.Priority;
      due_date?: string | null;
      estimated_days?: number | null;
      /** 文档里这条的日期，入库时回填成创建时间 */
      occurred_on?: string | null;
      completed_on?: string | null;
      /** 条目自带的人天 */
      days?: number | null;
      /** 所属分组标题 */
      group?: string | null;
      /** 分组标题上的人天（【报N天工时】） */
      group_days?: number | null;
      matched: string[];
      confidence: number;
      /** 需要人工确认的地方 */
      warning?: string | null;
      selected: boolean;
      /** 确认入库时一并写入附件的图片 */
      images: ParsedImage[];
    }

    interface Options {
      llm_available: boolean;
      max_upload_mb: number;
      supported_extensions: string[];
      legacy_extensions: Record<string, string>;
    }

    interface ParseResult {
      filename: string;
      file_type: string;
      char_count: number;
      entry_count: number;
      /** rule / llm，本次用了哪个引擎 */
      source: string;
      llm_available: boolean;
      /** 含图片时的一次性导入批次 */
      import_id?: string | null;
      entries: ParsedEntry[];
      warnings: string[];
    }

    interface CommitEntry {
      title: string;
      type?: Api.Item.Type;
      description?: string | null;
      source?: string | null;
      raw_text?: string | null;
      status?: Api.Item.Status;
      priority?: Api.Item.Priority;
      due_date?: string | null;
      estimated_days?: number | null;
      occurred_on?: string | null;
      completed_on?: string | null;
      project_id?: number | null;
      assignee_id?: number | null;
      tag_ids?: number[];
      /** 顺手报一笔工时；不填就不报 */
      work_days?: number | null;
      work_date?: string | null;
      /** 解析阶段分配给这条记录的图片 */
      image_keys?: string[];
    }

    interface CommitPayload {
      import_id?: string | null;
      /** 兜底项目：条目自己没带项目就用它 */
      project_id?: number | null;
      assignee_id?: number | null;
      create_worklogs?: boolean;
      entries: CommitEntry[];
    }

    interface CommitResult {
      created: number;
      worklogs: number;
      attachments: number;
      items: Api.Item.ListItem[];
    }
  }
}
