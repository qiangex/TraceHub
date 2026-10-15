import axios from 'axios'
import type { AxiosError, AxiosInstance, AxiosRequestConfig, AxiosResponse } from 'axios'

import { getServiceBaseURL } from '@/utils/service'

import { extractErrorMessage, getAuthorization, handleUnauthorized, parseFilename, showErrorMsg } from './shared'
import type { RequestInstanceState } from './type'

export const requestState: RequestInstanceState = { errMsgStack: [] }

/**
 * 唯一的 axios 实例。
 *
 * 后端是标准 REST：HTTP 状态码就是结果，响应体直接是数据，没有 { code, data } 信封，
 * 所以这里不做业务码判断，只做三件事：注入令牌、把错误归一化成可读文案、401 时清登录态。
 */
export const http: AxiosInstance = axios.create({
  baseURL: getServiceBaseURL(),
  timeout: 30000,
})

http.interceptors.request.use((config) => {
  const authorization = getAuthorization()
  if (authorization) {
    config.headers.Authorization = authorization
  }
  return config
})

http.interceptors.response.use(
  (response) => response,
  async (error: AxiosError) => {
    const status = error.response?.status
    const detail = extractErrorMessage(error.response?.data)
    // 登录接口自己也会返回 401，那是"密码错"，不是"登录过期"
    const isLoginRequest = Boolean(error.config?.url?.includes('/auth/login'))

    if (status === 401 && !isLoginRequest) {
      await handleUnauthorized()
      showErrorMsg(requestState, '登录已过期，请重新登录')
    } else if (detail) {
      showErrorMsg(requestState, detail)
    } else if (error.code === 'ECONNABORTED') {
      showErrorMsg(requestState, '请求超时，请稍后重试')
    } else if (!error.response) {
      showErrorMsg(requestState, '连不上后端服务，请确认服务已启动')
    } else {
      showErrorMsg(requestState, '请求失败，请稍后重试')
    }

    return Promise.reject(error)
  },
)

/** 发请求并直接拿到数据。业务接口都基于它，写法保持一致。 */
export function request<T>(config: AxiosRequestConfig): Promise<T> {
  return http.request<T>(config).then((response) => response.data)
}

/** 下载类请求：既要文件内容，也要后端给的原始文件名。 */
export function requestBlob(config: AxiosRequestConfig): Promise<{ blob: Blob; filename: string | null }> {
  return http
    .request<Blob>({ ...config, responseType: 'blob' })
    .then((response: AxiosResponse<Blob>) => ({
      blob: response.data,
      filename: parseFilename(response.headers['content-disposition']),
    }))
}
