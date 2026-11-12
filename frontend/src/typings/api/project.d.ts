declare namespace Api {
  /**
   * namespace Project
   *
   * backend api module: "projects"
   */
  namespace Project {
    type Status = 'active' | 'archived';

    interface ListItem {
      id: number;
      name: string;
      description?: string | null;
      dept_id: number;
      dept_name?: string | null;
      status: Status;
      sort_order: number;
      owner?: Api.User.Brief | null;
      created_at: string;
      updated_at: string;
    }

    /** 项目维度汇总：项目页一屏看清每个项目还有多少待办。 */
    interface Summary {
      project_id: number;
      name: string;
      dept_id?: number | null;
      dept_name?: string | null;
      total: number;
      pending: number;
      in_progress: number;
      done: number;
      on_hold: number;
      wont_do: number;
      overdue: number;
      stale: number;
    }

    interface CreatePayload {
      name: string;
      description?: string | null;
      dept_id?: number | null;
      owner_id?: number | null;
      status?: Status;
      sort_order?: number;
    }

    type UpdatePayload = Partial<CreatePayload>;
  }
}
