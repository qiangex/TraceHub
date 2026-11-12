declare namespace Api {
  namespace Role {
    interface ListItem {
      id: number;
      role_name: string;
      role_key: string;
      role_sort: number;
      data_scope: string;
      menu_check_strictly: boolean;
      dept_check_strictly: boolean;
      status: '0' | '1';
      remark: string | null;
      user_count: number;
      created_at: string;
      updated_at: string;
    }

    interface Detail extends ListItem {
      menu_ids: number[];
      dept_ids: number[];
    }

    interface Brief {
      id: number;
      role_name: string;
      role_key: string;
      status: '0' | '1';
    }

    interface CreatePayload {
      role_name: string;
      role_sort: number;
      status: '0' | '1';
      remark?: string | null;
    }

    interface UpdatePayload {
      role_name?: string;
      role_sort?: number;
      status?: '0' | '1';
      remark?: string | null;
    }

    interface PermissionUpdatePayload {
      data_scope: string;
      menu_check_strictly: boolean;
      dept_check_strictly: boolean;
      menu_ids: number[];
      dept_ids: number[];
    }

    interface UsersUpdatePayload {
      user_ids: number[];
    }
  }
}
