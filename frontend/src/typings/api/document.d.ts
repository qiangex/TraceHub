declare namespace Api {
  /**
   * namespace Document
   *
   * backend api module: "documents"
   *
   * 上传 Word / Markdown / Excel，解析成记录草稿，确认后入库。
   */
  namespace Document {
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
