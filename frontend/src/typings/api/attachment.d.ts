declare namespace Api {
  /**
   * namespace Attachment
   *
   * backend api module: "attachments"
   */
  namespace Attachment {
    interface ListItem {
      id: number;
      filename: string;
      content_type?: string | null;
      size: number;
      uploader?: Api.User.Brief | null;
      created_at: string;
      /** 下载地址由后端按 id 生成 */
      url: string;
    }
  }
}
