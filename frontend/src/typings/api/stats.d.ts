declare namespace Api {
  /**
   * namespace Stats
   *
   * backend api module: "stats"
   */
  namespace Stats {
    interface Overview {
      total: number;
      open_total: number;
      overdue: number;
      stale: number;
      due_today: number;
      by_status: Api.Common.CountBucket[];
      by_type: Api.Common.CountBucket[];
      by_priority: Api.Common.CountBucket[];
    }

    interface TrendPoint {
      day: string;
      created: number;
      completed: number;
    }

    interface WorkloadItem {
      user_id: number;
      display_name: string;
      open_count: number;
    }
  }
}
