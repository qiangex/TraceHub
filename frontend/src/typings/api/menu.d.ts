declare namespace Api {
  namespace Menu {
    type MenuType = 'M' | 'C' | 'F';

    interface Node {
      id: number;
      parent_id: number | null;
      menu_name: string;
      order_num: number;
      path: string | null;
      route_name: string | null;
      component: string | null;
      query_param: string | null;
      is_frame: 'Y' | 'N';
      is_cache: 'Y' | 'N';
      menu_type: MenuType;
      visible: '0' | '1';
      status: '0' | '1';
      perms: string | null;
      icon: string | null;
      active_menu: string | null;
      remark: string | null;
      children: Node[];
      created_at: string;
      updated_at: string;
    }

    interface CreatePayload {
      parent_id: number | null;
      menu_name: string;
      order_num: number;
      path?: string | null;
      route_name?: string | null;
      component?: string | null;
      query_param?: string | null;
      is_frame: 'Y' | 'N';
      is_cache: 'Y' | 'N';
      menu_type: MenuType;
      visible: '0' | '1';
      status: '0' | '1';
      perms?: string | null;
      icon?: string | null;
      active_menu?: string | null;
      remark?: string | null;
    }

    type UpdatePayload = Partial<CreatePayload>;

    interface CascadeDeletePayload {
      menu_ids: number[];
    }
  }
}
