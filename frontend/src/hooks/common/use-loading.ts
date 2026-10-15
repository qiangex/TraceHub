import { ref } from 'vue'

/** 请求中的 loading 状态。提供 wrap，避免各处重复写 try/finally。 */
export function useLoading(initial = false) {
  const loading = ref(initial)

  function startLoading() {
    loading.value = true
  }

  function endLoading() {
    loading.value = false
  }

  async function withLoading<T>(task: () => Promise<T>): Promise<T> {
    startLoading()
    try {
      return await task()
    } finally {
      endLoading()
    }
  }

  return { loading, startLoading, endLoading, withLoading }
}
