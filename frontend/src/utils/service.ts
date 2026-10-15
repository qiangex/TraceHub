/**
 * 后端地址只有这一处来源。
 * 开发期走 Vite 代理（/api），需要直连别的环境时用 VITE_SERVICE_BASE_URL 覆盖。
 */
export function getServiceBaseURL(): string {
  return import.meta.env.VITE_SERVICE_BASE_URL || '/api/v1'
}
