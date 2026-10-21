declare namespace Api {
  namespace Role {
    interface Role {
      id: number;
      role_name: string;
      role_key: string;
      role_sort: number;
      data_scope: string;
      menu_check_strictly: boolean;
      dept_check_strictly: boolean;
      status: '0' | '1';
      is_builtin: boolean;
      remark: string | null;
      user_count: number;
      created_at: string;
      updated_at: string;
    }

    interface Detail extends Role {
      menu_ids: number[];
      dept_ids: number[];
    }

    interface Brief {
      id: number;
      role_name: string;
      role_key: string;
    }

    interface CreatePayload {
      role_name: string;
      role_sort: number;
      data_scope?: string;
      menu_check_strictly?: boolean;
      dept_check_strictly?: boolean;
      status: '0' | '1';
      remark?: string | null;
      menu_ids?: number[];
      dept_ids?: number[];
    }

    type UpdatePayload = Partial<CreatePayload>;

    interface UserUpdatePayload {
      user_ids: number[];
    }
  }
}
