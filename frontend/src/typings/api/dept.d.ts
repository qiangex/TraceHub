declare namespace Api {
  namespace Dept {
    interface Node {
      id: number;
      parent_id: number | null;
      ancestors: string;
      dept_name: string;
      order_num: number;
      leader_id: number | null;
      leader_name: string | null;
      phone_number: string | null;
      email: string | null;
      status: '0' | '1';
      remark: string | null;
      user_count: number;
      children: Node[];
      created_at: string;
      updated_at: string;
    }

    interface Brief {
      id: number;
      parent_id: number | null;
      dept_name: string;
      status: '0' | '1';
      children: Brief[];
    }

    interface CreatePayload {
      parent_id: number | null;
      dept_name: string;
      order_num: number;
      leader_id?: number | null;
      phone_number?: string | null;
      email?: string | null;
      status: '0' | '1';
      remark?: string | null;
    }

    type UpdatePayload = Partial<CreatePayload>;
  }
}
