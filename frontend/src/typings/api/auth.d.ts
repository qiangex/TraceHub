declare namespace Api {
  /**
   * namespace Auth
   *
   * backend api module: "auth"
   */
  namespace Auth {
    /** 后端 /auth/login 的返回 */
    interface LoginResult {
      access_token: string;
      token_type: string;
      user: CurrentUser;
    }

    interface CurrentUser extends Api.User.User {
      role_keys: string[];
      permissions: string[];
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
      roles: string[];
      buttons: string[];
    }
  }
}
