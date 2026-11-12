import { computed, reactive, ref } from 'vue';
import { useRoute } from 'vue-router';
import { defineStore } from 'pinia';
import { useLoading } from '@sa/hooks';
import { localStg } from '@/utils/storage';
import { fetchCurrentUser, login as loginRequest, logout as logoutRequest } from '@/service/api';
import { $t } from '@/locales';
import { useRouterPush } from '@/hooks/common/router';
import { SetupStoreId } from '@/enum';
import { useRouteStore } from '../route';
import { useTabStore } from '../tab';
import { clearAuthStorage, getToken } from './shared';

export const useAuthStore = defineStore(SetupStoreId.Auth, () => {
  const route = useRoute();
  const routeStore = useRouteStore();
  const tabStore = useTabStore();
  const { toLogin, redirectFromLogin } = useRouterPush(false);
  const { loading: loginLoading, startLoading, endLoading } = useLoading();

  const token = ref('');

  const emptyUserInfo = (): Api.Auth.UserInfo => ({
    userId: '',
    userName: '',
    deptId: null,
    buttons: [],
    menuRouteKeys: [],
    menuRoutes: []
  });
  const userInfo: Api.Auth.UserInfo = reactive(emptyUserInfo());

  /** Is login */
  const isLogin = computed(() => Boolean(token.value));

  /** Reset auth store */
  async function resetStore() {
    recordUserId();

    clearAuthStorage();

    token.value = '';
    Object.assign(userInfo, emptyUserInfo());

    if (!route.meta.constant) {
      await toLogin();
    }

    tabStore.cacheTabs();
    await routeStore.resetStore();
  }

  /** Record the user ID of the previous login session Used to compare with the current user ID on next login */
  function recordUserId() {
    if (!userInfo.userId) {
      return;
    }

    // Store current user ID locally for next login comparison
    localStg.set('lastLoginUserId', userInfo.userId);
  }

  /**
   * Check if current login user is different from previous login user If different, clear all tabs
   *
   * @returns {boolean} Whether to clear all tabs
   */
  function checkTabClear(): boolean {
    if (!userInfo.userId) {
      return false;
    }

    const lastLoginUserId = localStg.get('lastLoginUserId');

    // Clear all tabs if current user is different from previous user
    if (!lastLoginUserId || lastLoginUserId !== userInfo.userId) {
      localStg.remove('globalTabs');
      tabStore.clearTabs();

      localStg.remove('lastLoginUserId');
      return true;
    }

    localStg.remove('lastLoginUserId');
    return false;
  }

  /**
   * Login
   *
   * @param userName User name
   * @param password Password
   * @param [redirect=true] Whether to redirect after login. Default is `true`
   */
  async function login(userName: string, password: string, redirect = true) {
    startLoading();

    const { data: loginResult, error } = await loginRequest(userName, password);

    if (!error) {
      const pass = await loginByToken(loginResult);

      if (pass) {
        // Check if the tab needs to be cleared
        const isClear = checkTabClear();
        let needRedirect = redirect;

        if (isClear) {
          // If the tab needs to be cleared,it means we don't need to redirect.
          needRedirect = false;
        }
        await redirectFromLogin(needRedirect);

        window.$notification?.success({
          title: $t('page.login.common.loginSuccess'),
          content: $t('page.login.common.welcomeBack', { userName: userInfo.userName }),
          duration: 4500
        });
      }
    } else {
      await resetStore();
    }

    endLoading();
  }

  async function loginByToken(loginResult: Api.Auth.LoginResult) {
    // 1. stored in the localStorage, the later requests need it in headers
    localStg.set('token', loginResult.access_token);

    // 2. get user info
    const pass = await getUserInfo();

    if (pass) {
      token.value = loginResult.access_token;

      return true;
    }

    return false;
  }

  /** 先让后端撤销令牌，再清理本地登录态。 */
  async function logout() {
    await logoutRequest();

    // 401 时拦截器已经重置过登录态，避免重复跳转。
    if (token.value) {
      await resetStore();
    }
  }

  async function getUserInfo() {
    const { data: info, error } = await fetchCurrentUser();

    if (!error) {
      // 后端用户结构 → 前端登录态结构，soybean 的内置组件按后者消费
      Object.assign(userInfo, {
        userId: String(info.id),
        userName: info.display_name || info.username,
        deptId: info.dept_id ?? null,
        buttons: info.permissions ?? [],
        menuRouteKeys: info.menu_route_keys ?? [],
        menuRoutes: info.menu_routes ?? []
      });

      return true;
    }

    return false;
  }

  async function initUserInfo() {
    const maybeToken = getToken();

    if (maybeToken) {
      token.value = maybeToken;
      const pass = await getUserInfo();

      // 401 is already handled by the request interceptor, which clears the
      // token and resets routes. Only reset here for other failures.
      if (!pass && getToken()) {
        await resetStore();
      }
    }
  }

  return {
    token,
    userInfo,
    isLogin,
    loginLoading,
    resetStore,
    login,
    logout,
    initUserInfo
  };
});
