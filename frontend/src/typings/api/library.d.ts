declare namespace Api {
  /**
   * namespace Library
   *
   * backend api module: "library"
   *
   * 项目资料、版本、预览和记录依据。
   */
  namespace Library {
    type VersionStatus = 'processing' | 'ready' | 'failed';
    type RelationType = 'source' | 'evidence' | 'related';
    type UploadStatus = 'processing' | 'needs_confirmation' | 'duplicate' | 'resolved' | 'failed';
    type ImportStatus = 'processing' | 'ready' | 'importing' | 'imported' | 'unavailable';
    type PreviewKind = 'pdf' | 'text' | 'markdown' | 'sheet' | 'unavailable';

    interface Version {
      id: number;
      document_id: number;
      version_no: number;
      original_filename: string;
      content_type?: string | null;
      extension: string;
      size: number;
      sha256: string;
      status: VersionStatus;
      preview_status: string;
      ocr_status: string;
      index_status: string;
      match_score?: number | null;
      match_reason?: Record<string, unknown> | null;
      version_note?: string | null;
      uploader?: Api.User.Brief | null;
      created_at: string;
      updated_at: string;
      link_count: number;
    }

    interface Document {
      id: number;
      title: string;
      project_id?: number | null;
      project?: Api.Project.ListItem | null;
      dept_id: number;
      category: string;
      description?: string | null;
      uploader?: Api.User.Brief | null;
      status: 'active' | 'recycling';
      current_version_id?: number | null;
      current_version?: Version | null;
      version_count: number;
      link_count: number;
      import_status: ImportStatus;
      deleted_at?: string | null;
      created_at: string;
      updated_at: string;
    }

    interface Event {
      id: number;
      kind: string;
      message: string;
      meta?: Record<string, unknown> | null;
      actor?: Api.User.Brief | null;
      version?: Version | null;
      created_at: string;
    }

    interface Detail extends Document {
      versions: Version[];
      events: Event[];
    }

    interface VersionCandidate {
      document: Document;
      score: number;
      content_score: number;
      name_score: number;
      structure_score: number;
      reason: Record<string, unknown>;
    }

    interface UploadDraft {
      id: number;
      batch_id: string;
      project_id?: number | null;
      project?: Api.Project.ListItem | null;
      filename: string;
      title: string;
      category: string;
      extension: string;
      size: number;
      sha256: string;
      status: UploadStatus;
      candidate_document_id?: number | null;
      candidate_document?: Document | null;
      resolved_document_id?: number | null;
      resolved_version_id?: number | null;
      match_score?: number | null;
      match_reason?: Record<string, unknown> | null;
      error?: string | null;
      uploader?: Api.User.Brief | null;
      created_at: string;
      updated_at: string;
      display_status: string;
    }

    interface UploadResult {
      draft: UploadDraft;
    }

    interface DocumentHit {
      document: Document;
      version?: Version | null;
      snippet?: string | null;
      locator?: Record<string, unknown> | null;
      match_type: 'title' | 'filename' | 'keyword' | 'semantic';
      score: number;
      ocr_used: boolean;
      /** 被合并的同文件重复资料数量 */
      duplicate_count: number;
    }

    interface UploadOptions {
      file: File;
      projectId?: number | null;
      category?: string;
      title?: string;
      batchId?: string;
      versionNote?: string;
    }

    interface VersionUploadOptions {
      file: File;
      batchId?: string;
      versionNote?: string;
    }

    interface ResolvePayload {
      action: 'merge' | 'new_document' | 'ignore';
      document_id?: number | null;
      title?: string | null;
    }

    interface UpdatePayload {
      title?: string;
      project_id?: number | null;
      category?: string;
      description?: string | null;
    }

    interface Filters {
      project_id?: number | null;
      category?: string | null;
      keyword?: string;
      deleted?: boolean;
      page?: number;
      pageSize?: number;
    }

    interface Preview {
      kind: PreviewKind;
      filename: string;
      content_type?: string | null;
      text?: string | null;
      sheets: Array<{
        name: string;
        rows: string[][];
        truncated: boolean;
      }>;
      file_url?: string | null;
      download_url?: string | null;
      locator_support: string[];
      ocr_used: boolean;
      warning?: string | null;
    }

    interface LinkedItem {
      id: number;
      code: string;
      title: string;
      type: Api.Item.Type;
      status: Api.Item.Status;
      project_id?: number | null;
    }

    interface Link {
      id: number;
      document_id: number;
      version_id: number;
      item_id: number;
      relation_type: RelationType;
      locator?: Record<string, unknown> | null;
      quote?: string | null;
      note?: string | null;
      document?: Document | null;
      version?: Version | null;
      item?: LinkedItem | null;
      creator?: Api.User.Brief | null;
      created_at: string;
    }

    interface LinkCreatePayload {
      item_id: number;
      version_id?: number | null;
      relation_type?: RelationType;
      locator?: Record<string, unknown> | null;
      quote?: string | null;
      note?: string | null;
    }

  }
}
