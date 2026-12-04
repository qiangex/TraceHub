declare namespace Api {
  /**
   * namespace Ai
   *
   * backend api module: "ai"
   */
  namespace Ai {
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
      source: 'rule' | 'llm' | 'rule_llm_failed';
      warnings: string[];
      similar: Api.Item.SimilarHit[];
    }

    interface AskAnswer {
      question: string;
      answer: string;
      source: string;
      conditions: string[];
      total: number;
      items: Api.Item.ListItem[];
      documents: Api.Library.DocumentHit[];
      document_total: number;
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
        canceled: number;
        open: number;
        overdue: number;
        worklog_days: number;
      };
      sections: Record<string, string[]>;
      source: string;
      sources: string[];
    }

    interface Provider {
      id: number;
      name: string;
      provider_type: 'external' | 'local';
      base_url: string;
      has_api_key: boolean;
      api_key_masked?: string | null;
      current_model?: string | null;
      available_models: string[];
      role?: 'default' | 'fallback' | null;
      timeout_seconds: number;
      max_tokens: number;
      is_active: boolean;
      created_at: string;
      updated_at: string;
    }

    interface ProviderCreatePayload {
      name: string;
      provider_type: 'external' | 'local';
      base_url: string;
      api_key?: string | null;
      clear_api_key?: boolean;
      current_model?: string | null;
      timeout_seconds: number;
      max_tokens: number;
      is_active: boolean;
    }

    type ProviderUpdatePayload = Partial<ProviderCreatePayload>;

    interface Settings {
      total_timeout_seconds: number;
      log_capture_bodies: boolean;
      log_body_max_chars: number;
    }

    interface SettingsUpdatePayload {
      total_timeout_seconds: number;
      log_capture_bodies: boolean;
      log_body_max_chars: number;
    }

    interface ProviderModels {
      provider_id: number;
      models: string[];
      current_model?: string | null;
      fetched_at: string;
    }

    interface CallLog {
      id: number;
      request_id: string;
      attempt: number;
      user_id?: number | null;
      user_name?: string | null;
      usage_scene: string;
      provider_id?: number | null;
      provider_name: string;
      requested_model?: string | null;
      model: string;
      request_url?: string | null;
      request_method?: string | null;
      http_status?: number | null;
      upstream_request_id?: string | null;
      is_stream: boolean;
      finish_reason?: string | null;
      cost_amount?: string | number | null;
      cost_currency?: string | null;
      call_type: 'business' | 'model_refresh';
      success: boolean;
      latency_ms: number;
      input_tokens: number;
      output_tokens: number;
      total_tokens: number;
      fallback_used: boolean;
      error_type?: string | null;
      error_message?: string | null;
      created_at: string;
    }

    interface CallLogDetail extends CallLog {
      request_body?: string | null;
      response_body?: string | null;
    }

    interface CallLogFilters {
      start_date?: string | null;
      end_date?: string | null;
      provider_id?: number | null;
      model?: string | null;
      success?: boolean | null;
      call_type?: 'business' | 'model_refresh' | null;
      scene?: string | null;
      page?: number;
      pageSize?: number;
    }

    interface CallLogSummary {
      calls: number;
      successes: number;
      failures: number;
      success_rate: number;
      input_tokens: number;
      output_tokens: number;
      total_tokens: number;
      avg_latency_ms: number;
      fallback_switches: number;
    }

    interface CallLogOptions {
      providers: { value: number; label: string }[];
      models: string[];
      scenes: string[];
    }
  }
}
