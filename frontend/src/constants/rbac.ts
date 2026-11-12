/** 内置系统管理员角色标识；角色本身受保护，成员关系按账号单独判断。 */
export const PROTECTED_ADMIN_ROLE_KEY = 'admin';
export const PROTECTED_ADMIN_USERNAME = 'admin';

export function isProtectedAdminRole(roleKey: string | null | undefined) {
  return roleKey === PROTECTED_ADMIN_ROLE_KEY;
}

export function isProtectedAdminUser(user: Pick<Api.User.Detail, 'username'>) {
  return user.username === PROTECTED_ADMIN_USERNAME;
}
