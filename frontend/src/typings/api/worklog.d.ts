declare namespace Api {
  /**
   * namespace Worklog
   *
   * backend api module: "worklogs"
   *
   * 工时单位统一是人天（支持 0.5 半日），不是小时。
   */
  namespace Worklog {
    type Kind = 'actual' | 'adjust';

    /** 一条报工明细。 */
    interface ListItem {
      id: number;
      item_id?: number | null;
      /** 记录编号 TH-128 */
      item_code: string;
      item_title: string;
      /** 工时标题 */
      title: string;
      /** 工作内容；未关联记录时作为主要展示内容 */
      content: string;
      project_id?: number | null;
      project_name?: string | null;
      dept_id: number;
      dept_name?: string | null;
      user?: Api.User.Brief | null;
      work_date: string;
      days: number;
      kind: Kind;
      note?: string | null;
      created_at: string;
    }

    interface CreatePayload {
      item_id?: number | null;
      title?: string | null;
      content?: string | null;
      project_id?: number | null;
      dept_id?: number | null;
      work_date: string;
      days: number;
      kind?: Kind;
      note?: string | null;
      /** 不传则记在当前登录人头上 */
      user_id?: number | null;
    }

    interface UpdatePayload {
      title?: string | null;
      content?: string | null;
      project_id?: number | null;
      dept_id?: number | null;
      work_date?: string;
      days?: number;
      kind?: Kind;
      note?: string | null;
      user_id?: number | null;
    }

    interface BatchDeletePayload {
      ids: number[];
    }

    interface BatchDeleteResult {
      deleted: number;
      missing: number[];
    }

    interface Filters {
      user_id?: number | null;
      item_id?: number | null;
      /** true 只看已关联记录，false 只看未关联记录 */
      has_item?: boolean | null;
      project_id?: number | null;
      kind?: Kind | null;
      /** YYYY-MM；给了它就不要再传 date_from / date_to */
      month?: string | null;
      date_from?: string | null;
      date_to?: string | null;
      /** 排序字段，前缀 - 表示倒序 */
      sort?: string;
      page?: number;
      pageSize?: number;
    }

    interface ReportFilters extends Filters {
      /** 只上报勾选的报工 ID */
      ids?: number[];
    }

    interface SummaryRow {
      key: string;
      label: string;
      days: number;
      /** 报工笔数 */
      count: number;
      /** 涉及记录数 */
      item_count: number;
    }

    interface Summary {
      total_days: number;
      total_count: number;
      item_count: number;
      by_month: SummaryRow[];
      by_user: SummaryRow[];
      by_project: SummaryRow[];
    }

    interface ReportEntry {
      item_id?: number | null;
      code: string;
      title: string;
      project_name?: string | null;
      days: number;
      worklog_count: number;
      last_work_date: string;
      /** 该工作项下的逐笔报工，用于汇总表展开查看 */
      worklogs: ListItem[];
    }

    interface ReportGroup {
      user?: Api.User.Brief | null;
      days: number;
      entries: ReportEntry[];
    }

    interface Report {
      start?: string | null;
      end?: string | null;
      total_days: number;
      total_items: number;
      groups: ReportGroup[];
      /** 可直接复制上报的 Markdown 清单 */
      text: string;
    }
  }
}
