declare namespace Api {
  /**
   * namespace CodeRepository
   *
   * backend api module: "code"
   */
  namespace CodeRepository {
    interface Repository {
      id: number;
      name: string;
      provider: string;
      svn_url?: string | null;
      svn_username?: string | null;
      has_svn_password: boolean;
      project_id?: number | null;
      project_name?: string | null;
      include_paths: string[];
      exclude_paths: string[];
      last_synced_revision: number;
      last_synced_at?: string | null;
      last_error?: string | null;
      sync_status: "idle" | "running" | "success" | "failed";
      sync_target_revision: number;
      sync_total_revisions: number;
      sync_processed_revisions: number;
      sync_imported: number;
      sync_duplicates: number;
      sync_linked_items: number;
      sync_started_at?: string | null;
      sync_finished_at?: string | null;
      sync_message?: string | null;
      is_active: boolean;
      created_at: string;
      updated_at: string;
    }

    interface RepositoryPayload {
      name?: string;
      svn_url?: string | null;
      svn_username?: string | null;
      svn_password?: string | null;
      clear_svn_password?: boolean;
      project_id?: number | null;
      include_paths?: string[];
      exclude_paths?: string[];
      is_active?: boolean;
    }

    interface SyncState {
      repository_id: number;
      status: "idle" | "running" | "success" | "failed";
      target_revision: number;
      total_revisions: number;
      processed_revisions: number;
      imported: number;
      duplicates: number;
      linked_items: number;
      last_synced_revision: number;
      last_synced_at?: string | null;
      started_at?: string | null;
      finished_at?: string | null;
      message?: string | null;
      error?: string | null;
    }

    interface Commit {
      id: number;
      repository_id: number;
      repository_name: string;
      revision: number;
      revision_label: string;
      author_name: string;
      committed_at: string;
      message: string;
      changed_files: number;
      added_lines: number;
      deleted_lines: number;
      binary_files: number;
      stats_complete: boolean;
      items: Api.Item.ListItem[];
    }

    interface CommitPath {
      action: string;
      path: string;
      added_lines?: number | null;
      deleted_lines?: number | null;
      binary: boolean;
    }

    interface CommitDetail extends Commit {
      changed_paths: CommitPath[];
      diff?: string | null;
      diff_truncated: boolean;
      diff_error?: string | null;
    }

    interface CommitFilters {
      repository_id?: number | null;
      project_id?: number | null;
      keyword?: string | null;
      start_date?: string | null;
      end_date?: string | null;
      page?: number;
      pageSize?: number;
    }
  }
}
