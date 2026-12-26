import type {
  AnalyticsOverview,
  AnalyticsSchema,
  AuditLogItem,
  ChatQueryResponse,
  ChatSessionDetail,
  ChatSessionSummary,
  DocumentChunkItem,
  DocumentItem,
  EvaluationRunItem,
  HealthStatus,
  LocalLlmStatus,
  RoleType,
  SqlResultPayload,
  TokenResponse,
  User,
} from "../types/api";

function resolveApiBase(): string {
  if (
    typeof window !== "undefined" &&
    !["localhost", "127.0.0.1", "::1"].includes(window.location.hostname)
  ) {
    return "/api/v1";
  }
  return import.meta.env.VITE_API_BASE_URL ?? "/api/v1";
}

const API_BASE = resolveApiBase();

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

async function request<T>(
  path: string,
  options: RequestInit = {},
  token?: string | null
): Promise<T> {
  const headers = new Headers(options.headers);
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }
  if (!(options.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  const resp = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  });

  if (!resp.ok) {
    let detail = `Request failed (${resp.status})`;
    try {
      const payload = (await resp.json()) as { detail?: unknown };
      if (typeof payload.detail === "string") {
        detail = payload.detail;
      } else if (Array.isArray(payload.detail) && payload.detail.length > 0) {
        detail = String((payload.detail[0] as { msg?: string }).msg ?? detail);
      } else if (
        payload.detail &&
        typeof payload.detail === "object" &&
        "message" in payload.detail &&
        typeof (payload.detail as { message?: unknown }).message === "string"
      ) {
        detail = (payload.detail as { message: string }).message;
      }
    } catch {
      // keep default detail
    }
    throw new ApiError(resp.status, detail);
  }

  if (resp.status === 204) {
    return undefined as T;
  }
  return (await resp.json()) as T;
}

export const api = {
  health: () => request<HealthStatus>("/health"),

  localLlmStatus: () => request<LocalLlmStatus>("/health/local-llm"),

  switchRuntimeLlm: (
    token: string,
    provider: "deterministic_offline" | "gemini" | "openai_compatible" | "local_ollama",
    model?: string
  ) =>
    request<{ llm_provider: string; llm_model: string }>(
      "/admin/llm-provider",
      {
        method: "PATCH",
        body: JSON.stringify({ provider, model }),
      },
      token
    ),

  login: (email: string, password: string) =>
    request<TokenResponse>("/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    }),

  register: (email: string, full_name: string, password: string) =>
    request<User>("/auth/register", {
      method: "POST",
      body: JSON.stringify({ email, full_name, password }),
    }),

  me: (token: string) => request<User>("/auth/me", {}, token),

  listDocuments: (token: string) => request<DocumentItem[]>("/documents", {}, token),

  uploadDocument: (token: string, file: File) => {
    const form = new FormData();
    form.append("file", file);
    return request<DocumentItem>(
      "/documents/upload",
      { method: "POST", body: form },
      token
    );
  },

  listDocumentChunks: (token: string, docId: string) =>
    request<DocumentChunkItem[]>(`/documents/${docId}/chunks`, {}, token),

  deleteDocument: (token: string, docId: string) =>
    request<void>(`/documents/${docId}`, { method: "DELETE" }, token),

  chatQuery: (
    token: string,
    payload: {
      question: string;
      session_id?: string | null;
      mode: "auto" | "doc_qa" | "analytics_sql" | "hybrid";
      top_k?: number;
    }
  ) =>
    request<ChatQueryResponse>(
      "/chat/query",
      { method: "POST", body: JSON.stringify(payload) },
      token
    ),

  listSessions: (token: string) => request<ChatSessionSummary[]>("/chat/sessions", {}, token),

  getSession: (token: string, sessionId: string) =>
    request<ChatSessionDetail>(`/chat/sessions/${sessionId}`, {}, token),

  deleteSession: (token: string, sessionId: string) =>
    request<void>(`/chat/sessions/${sessionId}`, { method: "DELETE" }, token),

  analyticsOverview: (token: string) =>
    request<AnalyticsOverview>("/analytics/overview", {}, token),

  analyticsSchema: (token: string) => request<AnalyticsSchema>("/analytics/schema", {}, token),

  analyticsQuery: (token: string, question: string) =>
    request<SqlResultPayload>(
      "/analytics/query",
      { method: "POST", body: JSON.stringify({ question }) },
      token
    ),

  exportReport: async (
    token: string,
    payload: Record<string, unknown>
  ): Promise<{ blob: Blob; filename: string }> => {
    const resp = await fetch(`${API_BASE}/reports/export`, {
      method: "POST",
      headers: {
        Authorization: `Bearer ${token}`,
        "Content-Type": "application/json",
      },
      body: JSON.stringify(payload),
    });
    if (!resp.ok) {
      throw new ApiError(resp.status, `Export failed (${resp.status})`);
    }
    const blob = await resp.blob();
    const fmt = payload.format === "csv" ? "csv" : "pdf";
    return { blob, filename: `enterprise_intelligence_report.${fmt}` };
  },

  latestEvaluation: (token: string) =>
    request<EvaluationRunItem | null>("/evaluation/latest", {}, token),

  runEvaluation: (token: string) =>
    request<EvaluationRunItem>("/evaluation/run", { method: "POST" }, token),

  listAuditLogs: (token: string, action?: string) =>
    request<AuditLogItem[]>(
      `/admin/audit-logs${action ? `?action=${encodeURIComponent(action)}` : ""}`,
      {},
      token
    ),

  listUsers: (token: string) => request<User[]>("/admin/users", {}, token),

  updateUserRole: (token: string, userId: string, role: RoleType, is_active?: boolean) =>
    request<User>(
      `/admin/users/${userId}/role`,
      { method: "PATCH", body: JSON.stringify({ role, is_active }) },
      token
    ),
};
