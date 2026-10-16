declare namespace Api {
  /**
   * namespace User
   *
   * backend api module: "users"
   */
  namespace User {
    type Role = 'admin' | 'member' | 'viewer';

    /** 下拉选择用的精简成员结构。 */
    interface Brief {
      id: number;
      username: string;
      display_name: string;
    }

    interface User extends Brief {
      email?: string | null;
      role: Role;
      avatar_url?: string | null;
      is_active: boolean;
      created_at: string;
    }

    interface CreatePayload {
      username: string;
      display_name: string;
      password: string;
      role: Role;
      email?: string | null;
    }

    interface UpdatePayload {
      display_name?: string;
      email?: string | null;
      role?: Role;
      password?: string;
      is_active?: boolean;
    }
  }
}
