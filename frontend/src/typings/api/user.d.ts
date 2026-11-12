declare namespace Api {
  /**
   * namespace User
   *
   * backend api module: "users"
   */
  namespace User {
    /** 下拉选择用的精简成员结构。 */
    interface Brief {
      id: number;
      username: string;
      display_name: string;
      dept_id?: number | null;
      dept_name?: string | null;
      is_active: boolean;
    }

    interface Detail extends Brief {
      email?: string | null;
      dept_id?: number | null;
      dept_name?: string | null;
      phone_number?: string | null;
      job_title?: string | null;
      roles: Api.Role.Brief[];
      avatar_url?: string | null;
      is_active: boolean;
      login_date?: string | null;
      remark?: string | null;
      created_at: string;
    }

    interface CreatePayload {
      username: string;
      display_name: string;
      password: string;
      role_ids?: number[];
      dept_id?: number | null;
      phone_number?: string | null;
      job_title?: string | null;
      remark?: string | null;
      email?: string | null;
      is_active: boolean;
    }

    interface UpdatePayload {
      display_name?: string;
      email?: string | null;
      role_ids?: number[];
      dept_id?: number | null;
      phone_number?: string | null;
      job_title?: string | null;
      remark?: string | null;
      password?: string;
      is_active?: boolean;
    }
  }
}
