export type RoleType = "admin" | "analyst" | "viewer";

export interface User {
  id: string;
  email: string;
  full_name: string;
  role: RoleType;
  is_active: boolean;
  created_at: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  expires_in_minutes: number;
  user: User;
}

export interface HealthStatus {
  status: string;
  app_name: string;
  environment: string;
  database_dialect: string;
  database_connected: boolean;
  analytics_db_connected: boolean;
  llm_provider: string;
  llm_model: string;
  llm_api_key_configured: boolean;
  embedding_provider: string;
  embedding_model: string;
  reranker_provider: string;
  document_count: number;
  chunk_count: number;
}

export interface DocumentItem {
  id: string;
  filename: string;
  content_type: string;
  file_ext: string;
  file_size_bytes: number;
  sha256_hash: string;
  status: string;
  chunk_count: number;
  page_count: number;
  is_demo: boolean;
  uploaded_by: string | null;
  metadata_json: Record<string, unknown>;
  created_at: string;
}

export interface DocumentChunkItem {
  id: string;
  document_id: string;
  chunk_index: number;
  content: string;
  page_number: number | null;
  section_heading: string | null;
  sheet_name: string | null;
  row_range: string | null;
  token_count: number;
}

export interface CitationItem {
  citation_id: string;
  source_type: "document" | "sql_analytics";
  document_id?: string | null;
  document_name?: string | null;
  page_number?: number | null;
  section_heading?: string | null;
  sheet_name?: string | null;
  row_range?: string | null;
  chunk_id?: string | null;
  table_names: string[];
  executed_sql?: string | null;
  row_count?: number | null;
  score?: number | null;
  excerpt: string;
}

export interface TraceStep {
  node: string;
  status: string;
  duration_ms: number;
  summary: string;
}

export interface TokenUsage {
  prompt_tokens: number;
  system_query_tokens: number;
  context_tokens_raw: number;
  context_tokens_sent: number;
  completion_tokens: number;
  total_tokens: number;
  tokens_saved: number;
  savings_pct: number;
  budget_limit: number;
  chunks_raw: number;
  chunks_kept: number;
  source: "provider_exact" | "estimated_provider" | "estimated_offline" | "policy_guardrail" | string;
  tokenizer: string;
}

export interface ChartSpec {
  chart_type: string;
  title: string;
  x_key?: string | null;
  y_keys: string[];
}

export interface SqlResultPayload {
  status: string;
  question: string;
  generated_sql?: string | null;
  referenced_tables: string[];
  columns: string[];
  rows: Record<string, unknown>[];
  row_count: number;
  refusal_reason?: string | null;
  chart_spec?: ChartSpec | null;
  execution_ms: number;
  strategy?: string;
}

export type GroundingStatus =
  | "grounded"
  | "partially_grounded"
  | "insufficient_evidence"
  | "refused";

export interface ChatQueryResponse {
  session_id: string;
  message_id: string;
  question: string;
  route_taken: string;
  answer: string;
  grounding_status: GroundingStatus;
  citations: CitationItem[];
  agent_trace: TraceStep[];
  sql_result?: SqlResultPayload | null;
  token_usage?: TokenUsage | null;
  llm_provider: string;
  llm_model: string;
  latency_ms: number;
}

export interface ChatSessionSummary {
  id: string;
  title: string;
  created_at: string;
  updated_at: string;
}

export interface ChatMessageRecord {
  id: string;
  session_id: string;
  role: "user" | "assistant";
  content: string;
  grounding_status: GroundingStatus | null;
  citations_json: CitationItem[];
  agent_trace_json: TraceStep[];
  sql_result_json: SqlResultPayload | null;
  token_usage_json?: TokenUsage | null;
  latency_ms: number | null;
  created_at: string;
}

export interface ChatSessionDetail extends ChatSessionSummary {
  messages: ChatMessageRecord[];
}

export interface BarDrilldownItem {
  subtitle: string;
  metric_label: string;
  unit: "usd" | "pct" | "number" | string;
  series: { label: string; value: number }[];
  footer: string;
}

export interface AnalyticsOverview {
  is_synthetic_demo_data: boolean;
  kpis: Record<string, number>;
  revenue_by_quarter: Record<string, unknown>[];
  revenue_by_region: Record<string, unknown>[];
  revenue_by_product: Record<string, unknown>[];
  sla_by_priority: Record<string, unknown>[];
  recent_orders: Record<string, unknown>[];
  bar_drilldowns?: Record<string, BarDrilldownItem>;
}

export interface AnalyticsSchema {
  tables: { table_name: string; description: string; columns: string[] }[];
  forbidden_tables: string[];
  max_rows: number;
  statement_timeout_ms: number;
  sample_questions: string[];
}

export interface AuditLogItem {
  id: number;
  user_id: string | null;
  user_email: string | null;
  user_role: string | null;
  action: string;
  resource_type: string;
  resource_id: string | null;
  status: string;
  details: Record<string, unknown>;
  ip_address: string | null;
  created_at: string;
}

export interface LocalLlmStatus {
  base_url: string;
  configured_model: string;
  reachable: boolean;
  installed_models: string[];
  recommended_6gb_model: string;
}

export interface EvaluationRunItem {
  id: string;
  dataset_name: string;
  llm_provider: string;
  embedding_provider: string;
  reranker_provider: string;
  metrics_json: {
    total_cases: number;
    retrieval_recall_at_k: number;
    retrieval_precision_at_k: number;
    mrr: number;
    citation_grounding_rate: number;
    zero_fabricated_citation_pass_rate: number;
    sql_policy_accuracy: number;
    avg_latency_ms: number;
    p95_latency_ms: number;
    ragas_status?: string;
    deepeval_status?: string;
  };
  details_json: Record<string, unknown>[];
  created_at: string;
}
