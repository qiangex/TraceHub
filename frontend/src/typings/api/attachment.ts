import type { UserBrief } from './user'

export interface Attachment {
  id: number
  filename: string
  content_type?: string | null
  size: number
  uploader?: UserBrief | null
  created_at: string
  /** 下载地址由后端按 id 生成 */
  url: string
}
