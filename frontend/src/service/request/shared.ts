import type { AxiosError } from 'axios';
import { localStg } from '@/utils/storage';
import type { RequestInstanceState } from './type';

/** 组装 Authorization 请求头 */
export function getAuthorization() {
  const token = localStg.get('token');

  return token ? `Bearer ${token}` : null;
}

/** 是否是登录接口的请求（登录接口的 401 属于"账号或密码错误"，不是登录过期） */
export function isLoginRequest(error: AxiosError) {
  return Boolean(error.config?.url?.includes('/auth/login'));
}

/**
 * 从后端错误响应体里取出可读文案。
 *
 * FastAPI 的错误体固定是 `{ detail: ... }`，detail 可能是字符串，也可能是校验错误的数组。
 */
export function getBackendMessage(data: unknown): string {
  if (!data) {
    return '';
  }

  if (typeof data === 'string') {
    return data;
  }

  if (typeof data !== 'object') {
    return '';
  }

  const { detail, msg } = data as { detail?: unknown; msg?: unknown };

  if (typeof detail === 'string') {
    return detail;
  }

  if (Array.isArray(detail)) {
    return detail
      .map(item => {
        if (!item || typeof item !== 'object') {
          return '';
        }

        const { loc, msg: itemMsg } = item as { loc?: unknown[]; msg?: unknown };
        const field = Array.isArray(loc) ? loc.filter(part => part !== 'body').join('.') : '';
        const text = typeof itemMsg === 'string' ? itemMsg : '';

        return field ? `${field}: ${text}` : text;
      })
      .filter(Boolean)
      .join('；');
  }

  if (typeof msg === 'string') {
    return msg;
  }

  return '';
}

/**
 * 把筛选对象转成查询参数：空值丢掉，数组交给 request 的序列化器展开成重复参数。
 *
 * 台账的筛选条件基本都走这里，避免手写一堆 `if`。
 */
export function toQueryParams(input: object): Record<string, unknown> {
  const params: Record<string, unknown> = {};

  Object.entries(input).forEach(([key, value]) => {
    if (value === undefined || value === null || value === '') {
      return;
    }

    if (Array.isArray(value)) {
      if (value.length) {
        params[key] = value;
      }

      return;
    }

    if (value === false) {
      return;
    }

    params[key] = value;
  });

  return params;
}

/** FastAPI 的多值查询参数要求重复 key，不能使用 qs 默认的 `key[0]` 形式。 */
export function serializeQueryParams(params: Record<string, unknown>) {
  const search = new URLSearchParams();

  Object.entries(params).forEach(([key, value]) => {
    if (value === undefined || value === null) return;

    if (Array.isArray(value)) {
      value.forEach(item => search.append(key, String(item)));
      return;
    }

    search.append(key, String(value));
  });

  return search.toString();
}

/** 从 Content-Disposition 里取文件名，兼容 RFC 5987 的中文名。 */
export function parseFilename(header: unknown): string | null {
  if (typeof header !== 'string') {
    return null;
  }

  const encoded = /filename\*=UTF-8''([^;]+)/i.exec(header);

  if (encoded) {
    try {
      return decodeURIComponent(encoded[1]);
    } catch {
      return null;
    }
  }

  const plain = /filename="?([^";]+)"?/i.exec(header);

  return plain ? plain[1] : null;
}

export function showErrorMsg(state: RequestInstanceState, message: string) {
  if (!state.errMsgStack?.length) {
    state.errMsgStack = [];
  }

  const isExist = state.errMsgStack.includes(message);

  if (!isExist) {
    state.errMsgStack.push(message);

    window.$message?.error(message, {
      onLeave: () => {
        state.errMsgStack = state.errMsgStack.filter(msg => msg !== message);

        setTimeout(() => {
          state.errMsgStack = [];
        }, 5000);
      }
    });
  }
}
