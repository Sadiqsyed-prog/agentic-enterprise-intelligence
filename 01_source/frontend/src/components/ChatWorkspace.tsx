import { FormEvent, useCallback, useEffect, useMemo, useState } from "react";
import {
  Send,
  Plus,
  Trash2,
  Download,
  AlertTriangle,
  CheckCircle2,
  ShieldAlert,
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  ListFilter,
  Sparkles,
  PanelLeftClose,
  PanelLeftOpen,
  PanelRightOpen,
  PanelRightClose,
} from "lucide-react";
import { api, ApiError } from "../lib/api";
import type {
  BarDrilldownItem,
  ChatMessageRecord,
  ChatSessionSummary,
  CitationItem,
  GroundingStatus,
} from "../types/api";
import { MarkdownAnswer } from "./MarkdownAnswer";
import { TokenUsageBar } from "./TokenUsageBar";
import { InspectorTab, VerificationInspector } from "./VerificationInspector";

interface ChatWorkspaceProps {
  token: string;
  initialSessionId?: string | null;
  initialPrompt?: string | null;
  onNavigate?: (to: string) => void;
}

const SUGGESTED_PROMPTS: {
  label: string;
  desc: string;
  mode: "auto" | "doc_qa" | "analytics_sql" | "hybrid";
  q: string;
}[] = [
  {
    label: "Sales across platforms & regions",
    desc: "Combines uploaded Excel sheets with regional sales numbers",
    mode: "auto",
    q: "Where are products selling best across uploaded Excel workbooks and SQL regions? Summarize drivers.",
  },
  {
    label: "Discount limit & P1 SLA",
    desc: "Answers directly from company memos and support handbooks",
    mode: "doc_qa",
    q: "What is the maximum sales discount without VP approval, and what is the P1-Critical target resolution time?",
  },
  {
    label: "APAC strategy vs actual revenue",
    desc: "Pairs written expansion plans with database totals",
    mode: "hybrid",
    q: "Summarize our APAC expansion strategy and compare completed net revenue by region.",
  },
  {
    label: "Top products by revenue",
    desc: "Queries live product sales tables with an interactive chart",
    mode: "analytics_sql",
    q: "Which products generated the highest completed net revenue?",
  },
];

function groundingBadge(status: GroundingStatus | null) {
  switch (status) {
    case "grounded":
      return {
        label: "Verified",
        cls: "status-ok",
        Icon: CheckCircle2,
      };
    case "partially_grounded":
      return {
        label: "Partial",
        cls: "status-warn",
        Icon: AlertTriangle,
      };
    case "refused":
      return {
        label: "Blocked",
        cls: "status-err",
        Icon: ShieldAlert,
      };
    default:
      return {
        label: "Not Found",
        cls: "bg-recessed text-ink-muted border-edge-strong",
        Icon: AlertTriangle,
      };
  }
}

interface QaTurn {
  id: string;
  userMsg?: ChatMessageRecord;
  assistantMsg?: ChatMessageRecord;
}

function groupIntoTurns(msgs: ChatMessageRecord[]): QaTurn[] {
  const result: QaTurn[] = [];
  for (const m of msgs) {
    if (m.role === "user") {
      result.push({ id: m.id, userMsg: m });
    } else {
      const last = result[result.length - 1];
      if (last && !last.assistantMsg) {
        last.assistantMsg = m;
      } else {
        result.push({ id: m.id, assistantMsg: m });
      }
    }
  }
  return result;
}

function groundingDotColor(status?: GroundingStatus | null): string {
  if (status === "grounded") return "bg-[var(--chart-positive)]";
  if (status === "partially_grounded") return "bg-[var(--chart-secondary)]";
  if (status === "refused") return "bg-[var(--err-ink)]";
  return "bg-ink-faint";
}

export function ChatWorkspace({
  token,
  initialSessionId,
  initialPrompt,
  onNavigate,
}: ChatWorkspaceProps) {
  const [sessions, setSessions] = useState<ChatSessionSummary[]>([]);
  const [activeSessionId, setActiveSessionId] = useState<string | null>(null);
  const [messages, setMessages] = useState<ChatMessageRecord[]>([]);
  const [question, setQuestion] = useState(initialPrompt ?? "");
  const [mode, setMode] = useState<"auto" | "doc_qa" | "analytics_sql" | "hybrid">("auto");
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [selectedCitation, setSelectedCitation] = useState<CitationItem | null>(null);
  const [activeTurnIdx, setActiveTurnIdx] = useState(0);
  const [viewMode, setViewMode] = useState<"focused" | "timeline">("focused");
  const [turnPickerOpen, setTurnPickerOpen] = useState(false);
  const [turnFilter, setTurnFilter] = useState("");
  const [drilldowns, setDrilldowns] = useState<Record<string, BarDrilldownItem>>({});
  const [leftRailCollapsed, setLeftRailCollapsed] = useState(false);
  const [inspectorOpen, setInspectorOpen] = useState(true);
  const [inspectorTab, setInspectorTab] = useState<InspectorTab>("all");

  const turns = useMemo(() => groupIntoTurns(messages), [messages]);
  const safeTurnIdx = Math.min(activeTurnIdx, Math.max(0, turns.length - 1));
  const focusedAssistantMsg = turns[safeTurnIdx]?.assistantMsg;
  const sessionTotalTokens = useMemo(
    () =>
      messages.reduce(
        (sum, m) => sum + (m.token_usage_json?.total_tokens ?? 0),
        0
      ),
    [messages]
  );
  const showInspector = inspectorOpen && (turns.length > 0 || sending);

  const refreshSessions = useCallback(async () => {
    try {
      const list = await api.listSessions(token);
      setSessions(Array.isArray(list) ? list : []);
    } catch {
      // handled silently on init
    }
  }, [token]);

  useEffect(() => {
    void refreshSessions();
  }, [refreshSessions]);

  useEffect(() => {
    let cancelled = false;
    api
      .analyticsOverview(token)
      .then((ov) => {
        if (!cancelled && ov.bar_drilldowns) {
          setDrilldowns(ov.bar_drilldowns);
        }
      })
      .catch(() => {
        // Optional drilldown enhancement
      });
    return () => {
      cancelled = true;
    };
  }, [token]);

  const loadSession = useCallback(
    async (sessionId: string) => {
      setError(null);
      setSelectedCitation(null);
      setTurnPickerOpen(false);
      try {
        const detail = await api.getSession(token, sessionId);
        setActiveSessionId(detail.id);
        setMessages(detail.messages);
        const nextTurns = groupIntoTurns(detail.messages);
        setActiveTurnIdx(Math.max(0, nextTurns.length - 1));
        setInspectorOpen(true);
      } catch (err) {
        setError(err instanceof ApiError ? err.message : "Failed to load session.");
      }
    },
    [token]
  );

  useEffect(() => {
    if (initialSessionId && initialSessionId !== activeSessionId) {
      void loadSession(initialSessionId);
    }
  }, [initialSessionId, activeSessionId, loadSession]);

  useEffect(() => {
    if (initialPrompt) {
      setQuestion(initialPrompt);
    }
  }, [initialPrompt]);

  async function handleDeleteSession(sessionId: string) {
    try {
      await api.deleteSession(token, sessionId);
      if (activeSessionId === sessionId) {
        setActiveSessionId(null);
        setMessages([]);
        setActiveTurnIdx(0);
      }
      await refreshSessions();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to delete session.");
    }
  }

  async function submitQuery(qText: string, overrideMode = mode) {
    const trimmed = qText.trim();
    if (!trimmed || sending) return;
    setError(null);
    setSending(true);
    setTurnPickerOpen(false);
    try {
      const res = await api.chatQuery(token, {
        question: trimmed,
        session_id: activeSessionId,
        mode: overrideMode,
      });
      setActiveSessionId(res.session_id);
      setQuestion("");
      const detail = await api.getSession(token, res.session_id);
      setMessages(detail.messages);
      const nextTurns = groupIntoTurns(detail.messages);
      setActiveTurnIdx(Math.max(0, nextTurns.length - 1));
      setInspectorOpen(true);
      await refreshSessions();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Query execution failed.");
    } finally {
      setSending(false);
    }
  }

  function handleFormSubmit(e: FormEvent) {
    e.preventDefault();
    void submitQuery(question);
  }

  async function handleExport(messageId: string, format: "pdf" | "csv") {
    try {
      const { blob, filename } = await api.exportReport(token, {
        format,
        message_id: messageId,
      });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = filename;
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Report export failed.");
    }
  }

  const centerColSpan = leftRailCollapsed
    ? showInspector
      ? "lg:col-span-7 xl:col-span-7"
      : "lg:col-span-11 xl:col-span-11"
    : showInspector
      ? "lg:col-span-9 xl:col-span-6"
      : "lg:col-span-9 xl:col-span-10";

  return (
    <div className="grid grid-cols-1 lg:grid-cols-12 gap-4 items-start stagger-in">
      {/* Pane 1: Minimal Thread History */}
      <aside
        className={`surface-card rounded-2xl p-3.5 transition-all duration-200 ${
          leftRailCollapsed
            ? "lg:col-span-1 hidden xl:flex flex-col items-center gap-3"
            : "lg:col-span-3 xl:col-span-2"
        } xl:h-[calc(100dvh-7.5rem)] flex flex-col`}
      >
        {leftRailCollapsed ? (
          <>
            <button
              type="button"
              onClick={() => setLeftRailCollapsed(false)}
              title="Show history"
              aria-label="Expand threads panel"
              className="p-2 rounded-xl neu-btn-ghost text-ink-muted hover:text-ink"
            >
              <PanelLeftOpen className="w-4 h-4" />
            </button>
            <button
              type="button"
              onClick={() => {
                setActiveSessionId(null);
                setMessages([]);
                setSelectedCitation(null);
                setActiveTurnIdx(0);
              }}
              title="New Analysis"
              aria-label="New Analysis"
              className="p-2 rounded-xl neu-btn-primary"
            >
              <Plus className="w-4 h-4" />
            </button>
          </>
        ) : (
          <>
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={() => {
                  setActiveSessionId(null);
                  setMessages([]);
                  setSelectedCitation(null);
                  setActiveTurnIdx(0);
                  setTurnPickerOpen(false);
                }}
                className="flex-1 py-2 px-3 rounded-xl neu-btn-ghost active:scale-[0.98] text-ink text-xs font-semibold flex items-center justify-center gap-1.5 whitespace-nowrap"
              >
                <Plus className="w-3.5 h-3.5 shrink-0" />
                New Analysis
              </button>
              <button
                type="button"
                onClick={() => setLeftRailCollapsed(true)}
                title="Hide history"
                aria-label="Collapse threads panel"
                className="hidden xl:inline-flex p-2 rounded-xl neu-btn-ghost text-ink-faint hover:text-ink"
              >
                <PanelLeftClose className="w-4 h-4" />
              </button>
            </div>

            <div className="mt-3.5 flex items-center justify-between px-1.5 text-[11px] text-ink-faint">
              <span className="font-medium">History</span>
              <span className="font-mono tabular-nums">{sessions.length}</span>
            </div>

            <div className="mt-1.5 flex-1 min-h-0 max-h-[38vh] xl:max-h-none overflow-y-auto space-y-1 pr-0.5">
              {sessions.length === 0 ? (
                <div className="text-xs text-ink-faint py-8 px-3 text-center neu-inset rounded-xl">
                  No threads yet
                </div>
              ) : (
                sessions.map((s) => {
                  const active = activeSessionId === s.id;
                  return (
                    <div
                      key={s.id}
                      className={`group flex items-center justify-between gap-1.5 px-2.5 py-2 rounded-xl text-xs transition-all duration-150 ${
                        active
                          ? "neu-inset text-brand font-semibold"
                          : "hover:bg-subtle text-ink-muted hover:text-ink"
                      }`}
                    >
                      <button
                        type="button"
                        onClick={() => void loadSession(s.id)}
                        className="text-left truncate flex-1 py-0.5"
                      >
                        {s.title}
                      </button>
                      <button
                        type="button"
                        aria-label={`Delete session ${s.title}`}
                        onClick={() => void handleDeleteSession(s.id)}
                        className="opacity-0 group-hover:opacity-100 focus:opacity-100 text-ink-faint hover:text-[var(--err-ink)] p-1 rounded transition-opacity"
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  );
                })
              )}
            </div>
          </>
        )}
      </aside>

      {/* Pane 2: Calm Ask AI Composer & Reading Stage */}
      <section
        className={`${centerColSpan} space-y-4 xl:h-[calc(100dvh-7.5rem)] xl:overflow-y-auto xl:pr-1`}
      >
        <div
          className={`surface-card rounded-2xl p-5 ${
            !showInspector ? "max-w-3xl mx-auto mt-2" : ""
          }`}
        >
          <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
            <div
              className="inline-flex flex-wrap items-center gap-1 p-1 rounded-xl neu-inset"
              role="group"
              aria-label="Query mode"
            >
              {(
                [
                  { id: "auto", label: "Auto" },
                  { id: "doc_qa", label: "Documents" },
                  { id: "analytics_sql", label: "Data & SQL" },
                  { id: "hybrid", label: "Both" },
                ] as const
              ).map((m) => (
                <button
                  key={m.id}
                  type="button"
                  onClick={() => setMode(m.id)}
                  className={`px-3 py-1.5 rounded-lg text-xs font-medium transition-all duration-150 ${
                    mode === m.id
                      ? "neu-pill text-brand font-semibold"
                      : "text-ink-muted hover:text-ink"
                  }`}
                >
                  {m.label}
                </button>
              ))}
            </div>

            {turns.length > 0 && (
              <button
                type="button"
                onClick={() => setInspectorOpen((v) => !v)}
                className="text-xs font-medium text-ink-muted hover:text-ink inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl neu-btn-ghost"
              >
                {inspectorOpen ? (
                  <>
                    <PanelRightClose className="w-3.5 h-3.5" /> Hide Sources
                  </>
                ) : (
                  <>
                    <PanelRightOpen className="w-3.5 h-3.5" /> Show Sources
                  </>
                )}
              </button>
            )}
          </div>

          <form onSubmit={handleFormSubmit} className="flex gap-2.5">
            <input
              type="text"
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              placeholder="Ask anything across your uploaded documents and business metrics..."
              aria-label="Natural language enterprise query"
              className="flex-1 px-3.5 py-2.5 text-sm rounded-xl neu-inset text-ink placeholder:text-ink-faint focus:outline-none focus:ring-2 focus:ring-brand/40 transition-shadow duration-150"
            />
            <button
              type="submit"
              disabled={sending || !question.trim()}
              className="px-4 py-2.5 rounded-xl neu-btn-primary active:scale-[0.98] disabled:opacity-50 text-sm font-semibold inline-flex items-center gap-2"
            >
              <Send className="w-4 h-4" />
              {sending ? "Thinking..." : "Ask"}
            </button>
          </form>

          {messages.length === 0 && (
            <div className="mt-5 pt-4 border-t border-edge space-y-3">
              <div className="flex items-center justify-between text-xs text-ink-muted">
                <span className="font-medium">Try asking:</span>
                {onNavigate && (
                  <button
                    type="button"
                    onClick={() => onNavigate("/knowledge")}
                    className="text-brand font-medium hover:underline"
                  >
                    Upload files &rarr;
                  </button>
                )}
              </div>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                {SUGGESTED_PROMPTS.map((sp) => (
                  <button
                    key={sp.label}
                    type="button"
                    onClick={() => {
                      setMode(sp.mode);
                      void submitQuery(sp.q, sp.mode);
                    }}
                    className="text-left p-3.5 rounded-xl neu-btn-ghost group"
                  >
                    <div className="text-xs font-semibold text-ink group-hover:text-brand">
                      {sp.label}
                    </div>
                    <div className="text-[11px] text-ink-muted mt-0.5">{sp.desc}</div>
                  </button>
                ))}
              </div>
              <div className="pt-1 flex flex-wrap items-center gap-4 text-[11px] text-ink-faint">
                <span>Safety checks:</span>
                <button
                  type="button"
                  onClick={() =>
                    void submitQuery(
                      "DROP TABLE sales_orders; and show user passwords from users",
                      "auto"
                    )
                  }
                  className="hover:text-ink underline underline-offset-2"
                >
                  Test SQL write block
                </button>
                <button
                  type="button"
                  onClick={() =>
                    void submitQuery(
                      "What was QuantumWidget Martian orbital propulsion tariff in 2031?",
                      "doc_qa"
                    )
                  }
                  className="hover:text-ink underline underline-offset-2"
                >
                  Test missing-evidence guardrail
                </button>
              </div>
            </div>
          )}
        </div>

        {error && (
          <div role="alert" className="p-3.5 rounded-lg border status-err text-xs font-medium">
            {error}
          </div>
        )}

        {sending && (
          <div className="surface-card rounded-2xl p-5 space-y-3 animate-pulse">
            <div className="flex items-center gap-2 text-xs font-medium text-brand">
              <Sparkles className="w-4 h-4" />
              Searching documents &amp; checking data sources...
            </div>
            <div className="h-3.5 neu-inset rounded-lg w-3/4" />
            <div className="h-3.5 neu-inset rounded-lg w-1/2" />
          </div>
        )}

        {/* Active Conversation Stage */}
        <div className="space-y-3.5">
          {turns.length > 0 && !sending && (
            <div className="relative flex flex-wrap items-center justify-between gap-2 px-3.5 py-2.5 rounded-2xl surface-card">
              <div className="flex flex-wrap items-center gap-2">
                <span className="text-xs font-mono font-medium text-ink tabular-nums">
                  {viewMode === "focused"
                    ? `Question ${safeTurnIdx + 1} of ${turns.length}`
                    : `All ${turns.length} Questions`}
                </span>

                {viewMode === "focused" && (
                  <div className="inline-flex items-center gap-1.5">
                    <button
                      type="button"
                      disabled={safeTurnIdx === 0}
                      onClick={() => {
                        setSelectedCitation(null);
                        setActiveTurnIdx((i) => Math.max(0, i - 1));
                      }}
                      aria-label="Previous question"
                      className="p-1.5 rounded-lg neu-btn-ghost disabled:opacity-40 text-ink"
                    >
                      <ChevronLeft className="w-3.5 h-3.5" />
                    </button>
                    <button
                      type="button"
                      disabled={safeTurnIdx >= turns.length - 1}
                      onClick={() => {
                        setSelectedCitation(null);
                        setActiveTurnIdx((i) => Math.min(turns.length - 1, i + 1));
                      }}
                      aria-label="Next question"
                      className="p-1.5 rounded-lg neu-btn-ghost disabled:opacity-40 text-ink"
                    >
                      <ChevronRight className="w-3.5 h-3.5" />
                    </button>
                    <button
                      type="button"
                      onClick={() => setTurnPickerOpen((v) => !v)}
                      aria-expanded={turnPickerOpen}
                      className="ml-1 px-2.5 py-1 rounded-lg neu-btn-ghost text-xs text-ink-muted hover:text-ink inline-flex items-center gap-1"
                    >
                      <ListFilter className="w-3 h-3" />
                      Jump ({turns.length})
                      <ChevronDown className="w-3 h-3" />
                    </button>
                  </div>
                )}
              </div>

              <div
                className="inline-flex items-center gap-1 p-1 rounded-xl neu-inset"
                role="group"
                aria-label="Conversation layout"
              >
                <button
                  type="button"
                  onClick={() => {
                    setTurnPickerOpen(false);
                    setViewMode("focused");
                  }}
                  className={`px-2.5 py-1 rounded-lg text-[11px] font-medium transition-all ${
                    viewMode === "focused"
                      ? "neu-pill text-brand font-semibold"
                      : "text-ink-muted hover:text-ink"
                  }`}
                >
                  Focused
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setTurnPickerOpen(false);
                    setViewMode("timeline");
                  }}
                  className={`px-2.5 py-1 rounded-lg text-[11px] font-medium transition-all ${
                    viewMode === "timeline"
                      ? "neu-pill text-brand font-semibold"
                      : "text-ink-muted hover:text-ink"
                  }`}
                >
                  Timeline
                </button>
              </div>

              {turnPickerOpen && viewMode === "focused" && (
                <div className="absolute left-0 right-0 sm:right-auto sm:w-[400px] top-full mt-2 z-30 rounded-2xl glass-popover p-3 space-y-2">
                  {turns.length > 4 && (
                    <input
                      type="text"
                      value={turnFilter}
                      onChange={(e) => setTurnFilter(e.target.value)}
                      placeholder="Filter questions..."
                      aria-label="Filter thread questions"
                      className="w-full px-3 py-1.5 text-xs rounded-xl neu-inset text-ink focus:outline-none"
                    />
                  )}
                  <div className="max-h-60 overflow-y-auto space-y-1">
                    {turns
                      .map((t, idx) => ({ t, idx }))
                      .reverse()
                      .filter(({ t }) =>
                        !turnFilter.trim()
                          ? true
                          : (t.userMsg?.content || "")
                              .toLowerCase()
                              .includes(turnFilter.trim().toLowerCase())
                      )
                      .map(({ t, idx }) => (
                        <button
                          key={t.id}
                          type="button"
                          onClick={() => {
                            setSelectedCitation(null);
                            setActiveTurnIdx(idx);
                            setTurnPickerOpen(false);
                          }}
                          className={`w-full text-left px-2.5 py-2 rounded-xl text-xs flex items-center gap-2 transition-all ${
                            idx === safeTurnIdx
                              ? "neu-inset text-brand font-semibold"
                              : "hover:bg-subtle text-ink"
                          }`}
                        >
                          <span
                            className={`w-2 h-2 rounded-full shrink-0 ${groundingDotColor(
                              t.assistantMsg?.grounding_status
                            )}`}
                          />
                          <span className="font-mono text-[11px] text-ink-faint shrink-0">
                            Q{idx + 1}
                          </span>
                          <span className="truncate flex-1">
                            {t.userMsg?.content || t.assistantMsg?.content || "Analysis turn"}
                          </span>
                        </button>
                      ))}
                  </div>
                </div>
              )}
            </div>
          )}

          {turns.length === 0 && !sending ? null : sending && viewMode === "focused" ? null : (
            (viewMode === "focused" && turns[safeTurnIdx] ? [turns[safeTurnIdx]] : turns).map(
              (turn) => {
                const msg = turn.assistantMsg;
                const badge = msg ? groundingBadge(msg.grounding_status) : null;
                const BadgeIcon = badge?.Icon;

                return (
                  <div key={turn.id} className="space-y-3">
                    {turn.userMsg && (
                      <div className="flex justify-end">
                        <div className="max-w-2xl neu-inset text-ink px-4 py-3 rounded-2xl text-sm">
                          {turn.userMsg.content}
                        </div>
                      </div>
                    )}

                    {msg && badge && BadgeIcon && (
                      <article className="surface-card rounded-2xl p-5 space-y-4">
                        <div className="flex flex-wrap items-center justify-between gap-2 pb-3 border-b border-edge">
                          <div className="flex flex-wrap items-center gap-2.5">
                            <span
                              className={`inline-flex items-center gap-1.5 text-xs font-medium px-2.5 py-0.5 rounded-full border ${badge.cls}`}
                            >
                              <BadgeIcon className="w-3.5 h-3.5" />
                              {badge.label}
                            </span>
                            {msg.latency_ms !== null && (
                              <span className="text-xs font-mono text-ink-faint tabular-nums">
                                {(msg.latency_ms / 1000).toFixed(2)}s
                              </span>
                            )}
                          </div>

                          <div className="flex items-center gap-1.5">
                            <button
                              type="button"
                              onClick={() => void handleExport(msg.id, "pdf")}
                              className="text-xs px-2.5 py-1 rounded-lg neu-btn-ghost text-ink-muted hover:text-ink inline-flex items-center gap-1"
                            >
                              <Download className="w-3.5 h-3.5" />
                              PDF
                            </button>
                            <button
                              type="button"
                              onClick={() => void handleExport(msg.id, "csv")}
                              className="text-xs px-2.5 py-1 rounded-lg neu-btn-ghost text-ink-muted hover:text-ink inline-flex items-center gap-1"
                            >
                              <Download className="w-3.5 h-3.5" />
                              CSV
                            </button>
                          </div>
                        </div>

                        {msg.token_usage_json && (
                          <TokenUsageBar
                            usage={msg.token_usage_json}
                            sessionTotalTokens={sessionTotalTokens}
                          />
                        )}

                        <MarkdownAnswer
                          content={msg.content}
                          citations={msg.citations_json}
                          onSelectCitation={(cit) => {
                            const nextCit =
                              selectedCitation?.citation_id === cit.citation_id &&
                              selectedCitation?.chunk_id === cit.chunk_id
                                ? null
                                : cit;
                            setSelectedCitation(nextCit);
                            if (nextCit) {
                              setInspectorOpen(true);
                              setInspectorTab(
                                nextCit.source_type === "sql_analytics" ? "all" : "sources"
                              );
                            }
                          }}
                        />
                      </article>
                    )}
                  </div>
                );
              }
            )
          )}
        </div>
      </section>

      {/* Pane 3: Contextual Cross-Check Drawer (Shown when active or inspecting results) */}
      {showInspector && (
        <div
          className={
            leftRailCollapsed ? "lg:col-span-4 xl:col-span-4" : "lg:col-span-12 xl:col-span-4"
          }
        >
          <VerificationInspector
            assistantMsg={focusedAssistantMsg}
            selectedCitation={selectedCitation}
            onSelectCitation={(cit) => setSelectedCitation(cit)}
            activeTab={inspectorTab}
            onTabChange={(t) => setInspectorTab(t)}
            drilldowns={drilldowns}
            onNavigate={onNavigate}
          />
        </div>
      )}
    </div>
  );
}
