import type { DialogApi, MessageApi } from 'naive-ui'

/**
 * 把 Naive UI 的 message / dialog 实例暴露给非组件代码（如 axios 拦截器）。
 * 实例由 App.vue 内部的 GlobalApiBinder 在 Provider 作用域内绑定。
 */
let messageApi: MessageApi | null = null
let dialogApi: DialogApi | null = null

export function bindFeedback(message: MessageApi, dialog: DialogApi) {
  messageApi = message
  dialogApi = dialog
}

export function message(): MessageApi | null {
  return messageApi
}

export interface ConfirmOptions {
  title?: string
  content: string
  positiveText?: string
  negativeText?: string
  danger?: boolean
}

/** 以 Promise 方式使用的确认框。 */
export function confirmDialog(options: ConfirmOptions): Promise<boolean> {
  return new Promise((resolve) => {
    if (!dialogApi) {
      resolve(window.confirm(options.content))
      return
    }
    dialogApi[options.danger ? 'warning' : 'info']({
      title: options.title ?? '确认操作',
      content: options.content,
      // 与 Naive UI 中文 locale 的确认按钮用词保持一致（Popconfirm 也是"确认"）
      positiveText: options.positiveText ?? '确认',
      negativeText: options.negativeText ?? '取消',
      onPositiveClick: () => resolve(true),
      onNegativeClick: () => resolve(false),
      onClose: () => resolve(false),
      onMaskClick: () => resolve(false),
    })
  })
}
