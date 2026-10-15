import { message } from '@/utils/feedback'
import { localStg } from '@/utils/storage'

import type { RequestInstanceState } from './type'

/** 同一句错误文案在这个时间窗内只提示一次，批量请求失败时不刷屏。 */
const ERROR_MUTE_MS = 2000

const lastShownAt = new Map<string, number>()

export function getAuthorization(): string | null {
  const token = localStg.get('token')
  return token ? `Bearer ${token}` : null
}

/**
 * 把筛选对象转成查询参数：空值丢掉，数组用重复参数表达。
 * 台账的筛选条件基本都走这里。
 */
export function toQueryParams(input: object): Record<string, unknown> {
  const params: Record<string, unknown> = {}

  Object.entries(input).forEach(([key, value]) => {
    if (value === undefined || value === null || value === '') return
    if (Array.isArray(value)) {
      if (value.length) params[key] = value
      return
    }
    if (value === false) return
    params[key] = value
  })

  return params
}

/**
 * 从错误响应里取出可读文案。
 * FastAPI 的 detail 可能是字符串，也可能是校验错误的数组。
 */
export function extractErrorMessage(data: unknown): string | null {
  if (!data || typeof data !== 'object') return null
  const detail = (data as { detail?: unknown }).detail

  if (typeof detail === 'string' && detail.trim()) return detail

  if (Array.isArray(detail)) {
    const messages = detail
      .map((entry) => (entry && typeof entry === 'object' ? (entry as { msg?: string }).msg : null))
      .filter((msg): msg is string => Boolean(msg))
    return messages.length ? messages.join('；') : null
  }

  return null
}

export function showErrorMsg(state: RequestInstanceState, content: string): void {
  const now = Date.now()
  const lastShown = lastShownAt.get(content) ?? 0
  if (lastShown && now - lastShown < ERROR_MUTE_MS) return

  lastShownAt.set(content, now)
  message()?.error(content)

  state.errMsgStack = [...state.errMsgStack, content].slice(-10)
}

/**
 * 登录态失效：清掉本地登录信息。
 * 跳转由路由守卫负责（守卫看到没有 token 就会去登录页并带上回跳地址）。
 */
export async function handleUnauthorized(): Promise<void> {
  const { useAuthStore } = await import('@/store/modules/auth')
  useAuthStore().resetStore()
}

/** 从 Content-Disposition 里取文件名，兼容 RFC 5987 的中文名。 */
export function parseFilename(header: unknown): string | null {
  if (typeof header !== 'string') return null

  const encoded = /filename\*=UTF-8''([^;]+)/i.exec(header)
  if (encoded) {
    try {
      return decodeURIComponent(encoded[1])
    } catch {
      return null
    }
  }

  const plain = /filename="?([^";]+)"?/i.exec(header)
  return plain ? plain[1] : null
}
