import { useAuthStore } from '@/store/modules/auth';

export function useAuth() {
  const authStore = useAuthStore();

  function hasAuth(codes: string | string[]) {
    if (!authStore.isLogin) {
      return false;
    }

    if (authStore.userInfo.buttons.includes('*')) {
      return true;
    }

    if (typeof codes === 'string') {
      return authStore.userInfo.buttons.includes(codes);
    }

    return codes.some(code => authStore.userInfo.buttons.includes(code));
  }

  function hasMenuAccess(menuKeys: string | string[]) {
    if (!authStore.isLogin) {
      return false;
    }

    const keys = typeof menuKeys === 'string' ? [menuKeys] : menuKeys;
    return keys.some(menuKey => authStore.userInfo.menuRouteKeys.includes(menuKey));
  }

  return {
    hasAuth,
    hasMenuAccess
  };
}
