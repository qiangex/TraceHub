declare namespace Api {
  /**
   * namespace Ai
   *
   * backend api module: "ai"
   */
  namespace Ai {
    interface Status {
      enabled: boolean;
      provider: string;
      model: string;
      fallback: string;
    }

    /** 一句话解析出的草稿，确认后才落库。 */
    interface ParseDraft {
      type: Api.Item.Type;
      title: string;
      description?: string | null;
      due_date?: string | null;
      priority: Api.Item.Priority;
      project_id?: number | null;
      project_name?: string | null;
      assignee_id?: number | null;
      assignee_name?: string | null;
      tag_ids: number[];
      tag_names: string[];
      matched: string[];
      confidence: number;
      source: 'rule' | 'llm';
      similar: Api.Item.SimilarHit[];
    }

    interface AskAnswer {
      question: string;
      answer: string;
      source: string;
      conditions: string[];
      total: number;
      items: Api.Item.ListItem[];
      query: Record<string, unknown>;
    }

    interface SummarizeResult {
      summary: string;
      source: string;
      log_count: number;
    }

    interface WeeklyReport {
      text: string;
      stats: {
        days: number;
        created: number;
        completed: number;
        open: number;
        overdue: number;
      };
      sections: Record<string, string[]>;
      source: string;
    }
  }
}
