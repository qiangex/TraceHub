declare namespace Api {
  /**
   * namespace Auth
   *
   * backend api module: "auth"
   */
  namespace Auth {
    interface MenuRouteMeta {
      route_key: string;
      menu_name: string;
      order_num: number;
      visible: '0' | '1';
      icon: string | null;
      active_menu: string | null;
      query_param: string | null;
      is_cache: 'Y' | 'N';
    }

    /** 后端 /system/auth/login 的返回 */
    interface LoginResult {
      access_token: string;
      token_type: string;
      user: CurrentUser;
    }

    interface CurrentUser extends Api.User.Detail {
      role_keys: string[];
      permissions: string[];
      menu_route_keys: string[];
      menu_routes: MenuRouteMeta[];
    }

    /**
     * 前端登录态里的用户信息。
     *
     * soybean 的内置组件（顶部头像、权限 hook 等）按这个结构消费，
     * 由 store 从后端用户结构映射而来。
     */
    interface UserInfo {
      userId: string;
      userName: string;
      deptId: number | null;
      buttons: string[];
      menuRouteKeys: string[];
      menuRoutes: Api.Auth.MenuRouteMeta[];
    }
  }
}
