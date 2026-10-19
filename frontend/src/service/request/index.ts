import type { AxiosError, AxiosResponse } from 'axios';
import { createFlatRequest } from '@sa/axios';
import { getServiceBaseURL } from '@/utils/service';
import { useAuthStore } from '@/store/modules/auth';
import {
  getAuthorization,
  getBackendMessage,
  isLoginRequest,
  serializeQueryParams,
  showErrorMsg
} from './shared';
import type { RequestInstanceState } from './type';

const isHttpProxy = import.meta.env.DEV && import.meta.env.VITE_HTTP_PROXY === 'Y';
const { baseURL } = getServiceBaseURL(import.meta.env, isHttpProxy);

/**
 * 全站唯一的请求实例。
 *
 * TraceHub 后端是标准 REST：HTTP 状态码就是结果，响应体直接是数据，没有 { code, data, msg } 信封，
 * 因此这里不做业务码判断，只做三件事：注入令牌、把错误归一化成可读文案、401 时清理登录态。
 *
 * 返回值沿用 soybean 的扁平结构 `{ data, error, response }`，`useTable` 等内置 hooks 依赖它。
 */
export const request = createFlatRequest(
  {
    baseURL,
    timeout: 30000,
    paramsSerializer: params => serializeQueryParams(params as Record<string, unknown>)
  },
  {
    defaultState: {
      errMsgStack: []
    } as RequestInstanceState,
    transform(response: AxiosResponse<unknown>) {
      // 后端响应体就是数据本身，直接返回
      return response.data;
    },
    async onRequest(config) {
      const authorization = getAuthorization();

      if (authorization) {
        config.headers.set('Authorization', authorization);
      }

      return config;
    },
    isBackendSuccess(response) {
      // axios 的 validateStatus 只放行 2xx/304，能走到这里即视为成功
      return response.status >= 200 && response.status < 300;
    },
    async onError(error: AxiosError) {
      const authStore = useAuthStore();
      const status = error.response?.status;
      const detail = getBackendMessage(error.response?.data);

      // 登录接口自己也会返回 401，那是"账号或密码错误"，不代表登录过期
      if (status === 401 && !isLoginRequest(error)) {
        await authStore.resetStore();
        showErrorMsg(request.state, detail || '登录已过期，请重新登录');
        return;
      }

      if (detail) {
        showErrorMsg(request.state, detail);
        return;
      }

      if (error.code === 'ECONNABORTED') {
        showErrorMsg(request.state, '请求超时，请稍后重试');
        return;
      }

      if (!error.response) {
        showErrorMsg(request.state, '连不上后端服务，请确认服务已启动');
        return;
      }

      showErrorMsg(request.state, '请求失败，请稍后重试');
    }
  }
);
