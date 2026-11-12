import { request } from '../request';

/**
 * Login
 *
 * @param username User name
 * @param password Password
 */
export function login(username: string, password: string) {
  return request<Api.Auth.LoginResult>({
    url: '/system/auth/login',
    method: 'post',
    data: {
      username,
      password
    }
  });
}

/** 当前登录用户 */
export function fetchCurrentUser() {
  return request<Api.Auth.CurrentUser>({ url: '/system/auth/me' });
}

/** 退出登录；后端会递增令牌版本，使已签发的令牌立即失效。 */
export function logout() {
  return request<void>({ url: '/system/auth/logout', method: 'post' });
}
