/**
 * localStorage 的薄封装。
 *
 * 统一前缀 + 类型化 key，页面里不再直接出现字符串形式的 localStorage 调用，
 * 将来换存储（sessionStorage / 加密）只有一个地方要改。
 */
export type StorageKey = 'token' | 'theme-settings' | 'tabs'

const PREFIX = 'tracehub-'

function storageKey(key: StorageKey) {
  return `${PREFIX}${key}`
}

export const localStg = {
  get(key: StorageKey): string | null {
    return window.localStorage.getItem(storageKey(key))
  },

  set(key: StorageKey, value: string): void {
    window.localStorage.setItem(storageKey(key), value)
  },

  remove(key: StorageKey): void {
    window.localStorage.removeItem(storageKey(key))
  },

  getJson<T>(key: StorageKey, fallback: T): T {
    const raw = this.get(key)
    if (!raw) return fallback
    try {
      return JSON.parse(raw) as T
    } catch {
      return fallback
    }
  },

  setJson(key: StorageKey, value: unknown): void {
    this.set(key, JSON.stringify(value))
  },
}
