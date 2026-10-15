/** 请求层的运行时状态。 */
export interface RequestInstanceState {
  /** 已经提示过的错误文案，用来避免同一个错误连着弹多次 */
  errMsgStack: string[]
}
