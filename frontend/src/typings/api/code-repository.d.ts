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
      repository_key: string;
      provider: string;
      svn_url?: string | null;
      svn_username?: string | null;
      project_id?: number | null;
      project_name?: string | null;
      include_paths: string[];
      exclude_paths: string[];
      last_synced_revision: number;
      last_synced_at?: string | null;
      last_error?: string | null;
      is_active: boolean;
      created_at: string;
      updated_at: string;
    }

    interface RepositoryPayload {
      name?: string;
      repository_key?: string;
      svn_url?: string | null;
      svn_username?: string | null;
      project_id?: number | null;
      include_paths?: string[];
      exclude_paths?: string[];
      is_active?: boolean;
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
