import { useState } from "react";
import {
  Check,
  ChevronDown,
  ChevronUp,
  Copy,
  Database,
  ExternalLink,
  FileText,
  GitBranch,
  Layers,
} from "lucide-react";
import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { BarDrilldownItem, ChatMessageRecord, CitationItem } from "../types/api";
import { SlidingBarChart } from "./SlidingBarChart";

export type InspectorTab = "all" | "sources" | "data" | "trace";

interface VerificationInspectorProps {
  assistantMsg: ChatMessageRecord | undefined;
  selectedCitation: CitationItem | null;
  onSelectCitation: (cit: CitationItem | null) => void;
  activeTab: InspectorTab;
  onTabChange: (tab: InspectorTab) => void;
  drilldowns: Record<string, BarDrilldownItem>;
  onNavigate?: (to: string) => void;
}

function formatAxisVal(v: unknown): string {
  const n = Number(v);
  if (Number.isNaN(n)) return String(v ?? "");
  if (Math.abs(n) >= 1_000_000) return `$${(n / 1_000_000).toFixed(1).replace(/\.0$/, "")}M`;
  if (Math.abs(n) >= 1000) return `$${(n / 1000).toFixed(0)}k`;
  return String(n);
}

function inferMetricFormat(key: string): "usd" | "pct" | "number" {
  const lower = key.toLowerCase();
  if (
    lower.includes("revenue") ||
    lower.includes("usd") ||
    lower.includes("budget") ||
    lower.includes("acv") ||
    lower.includes("price")
  ) {
    return "usd";
  }
  if (lower.includes("pct") || lower.includes("rate")) return "pct";
  return "number";
}

export function VerificationInspector({
  assistantMsg,
  selectedCitation,
  onSelectCitation,
  activeTab,
  onTabChange,
  drilldowns,
  onNavigate,
}: VerificationInspectorProps) {
  const [copiedSql, setCopiedSql] = useState(false);
  const [traceCollapsed, setTraceCollapsed] = useState(false);

  const citations = assistantMsg?.citations_json ?? [];
  const trace = assistantMsg?.agent_trace_json ?? [];
  const sqlRes = assistantMsg?.sql_result_json;
  const hasSql = Boolean(sqlRes && sqlRes.status === "executed" && sqlRes.rows.length > 0);
  const chartSpec = sqlRes?.chart_spec;

  function handleCopySql(sql: string) {
    void navigator.clipboard?.writeText(sql);
    setCopiedSql(true);
    setTimeout(() => setCopiedSql(false), 1500);
  }

  return (
    <aside
      aria-label="Cross-check verification inspector"
      className="surface-card rounded-2xl p-4 flex flex-col gap-3.5 xl:h-[calc(100dvh-7.5rem)] xl:overflow-y-auto"
    >
      {/* Inspector Header + Lens Tabs */}
      <div className="flex flex-wrap items-center justify-between gap-2 pb-3 border-b border-edge">
        <div className="flex items-center gap-2">
          <Layers className="w-4 h-4 text-brand" />
          <span className="font-display text-xs font-bold text-ink uppercase tracking-wider">
            Cross-Check Panel
          </span>
        </div>

        <div
          className="inline-flex items-center gap-0.5 p-1 rounded-xl neu-inset text-[11px] font-semibold"
          role="tablist"
          aria-label="Inspector sections"
        >
          {(
            [
              { id: "all", label: "All" },
              { id: "sources", label: `Sources (${citations.length})` },
              ...(hasSql ? [{ id: "data", label: "Data" }] : []),
              ...(trace.length > 0 ? [{ id: "trace", label: "Trace" }] : []),
            ] as const
          ).map((tab) => (
            <button
              key={tab.id}
              type="button"
              role="tab"
              aria-selected={activeTab === tab.id}
              onClick={() => onTabChange(tab.id as InspectorTab)}
              className={`px-2.5 py-1 rounded-lg transition-all ${
                activeTab === tab.id ? "neu-pill text-brand" : "text-ink-muted hover:text-ink"
              }`}
            >
              {tab.label}
            </button>
          ))}
        </div>
      </div>

      {!assistantMsg ? (
        <div className="py-6 px-3 space-y-3 text-xs text-ink-muted">
          <div className="font-display font-bold text-ink">
            Side-by-side Source Verification
          </div>
          <p className="leading-relaxed">
            Every response synchronizes verifiable provenance right here without scrolling:
          </p>
          <ul className="space-y-2 border-t border-edge pt-3">
            <li className="flex items-start gap-2">
              <FileText className="w-3.5 h-3.5 text-brand shrink-0 mt-0.5" />
              <span>Exact PDF, Word &amp; spreadsheet cell/row excerpts behind every [C*] tag</span>
            </li>
            <li className="flex items-start gap-2">
              <Database className="w-3.5 h-3.5 text-brand shrink-0 mt-0.5" />
              <span>Generated read-only SQL queries, result tables &amp; interactive charts</span>
            </li>
            <li className="flex items-start gap-2">
              <GitBranch className="w-3.5 h-3.5 text-brand shrink-0 mt-0.5" />
              <span>Bounded LangGraph execution trace with per-step latency</span>
            </li>
          </ul>
        </div>
      ) : (
        <div className="space-y-4">
          {/* Sources & Exact Excerpt Section */}
          {(activeTab === "all" || activeTab === "sources") && (
            <section className="space-y-2.5">
              <div className="flex items-center justify-between">
                <span className="text-[11px] font-semibold uppercase tracking-wider text-ink-faint">
                  Verified Sources ({citations.length})
                </span>
                {selectedCitation?.document_id && onNavigate && (
                  <button
                    type="button"
                    onClick={() =>
                      onNavigate(
                        `/knowledge?doc=${encodeURIComponent(selectedCitation.document_id || "")}`
                      )
                    }
                    className="text-[11px] font-semibold text-brand hover:underline inline-flex items-center gap-1"
                  >
                    Open in Vault
                    <ExternalLink className="w-3 h-3" />
                  </button>
                )}
              </div>

              {citations.length === 0 ? (
                <div className="text-xs text-ink-faint p-3.5 rounded-xl neu-inset">
                  No source citations attached to this response.
                </div>
              ) : (
                <div className="flex flex-wrap gap-2">
                  {citations.map((cit) => {
                    const isSelected =
                      selectedCitation?.citation_id === cit.citation_id &&
                      selectedCitation?.excerpt === cit.excerpt;
                    return (
                      <button
                        key={`${cit.citation_id}-${cit.chunk_id ?? cit.document_name ?? ""}`}
                        type="button"
                        onClick={() => onSelectCitation(isSelected ? null : cit)}
                        className={`text-xs px-2.5 py-1.5 rounded-xl inline-flex items-center gap-1.5 transition-all duration-150 ${
                          isSelected
                            ? "neu-inset text-brand font-semibold"
                            : "neu-btn-ghost text-ink"
                        }`}
                      >
                        <FileText className="w-3.5 h-3.5 text-brand shrink-0" />
                        <span className="font-mono font-semibold">[{cit.citation_id}]</span>
                        <span className="truncate max-w-[165px]">
                          {cit.document_name || cit.table_names.join(", ")}
                        </span>
                        {cit.page_number ? (
                          <span className="text-ink-faint font-mono text-[11px]">
                            p.{cit.page_number}
                          </span>
                        ) : null}
                      </button>
                    );
                  })}
                </div>
              )}

              {selectedCitation &&
                citations.some(
                  (c) =>
                    c.citation_id === selectedCitation.citation_id &&
                    c.excerpt === selectedCitation.excerpt
                ) && (
                  <div className="p-3.5 rounded-2xl neu-inset text-xs space-y-2.5">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="font-semibold text-ink flex flex-wrap items-center gap-1.5 min-w-0">
                        <span className="font-mono px-1.5 py-0.5 rounded bg-brand-soft text-brand border border-brand-edge">
                          {selectedCitation.citation_id}
                        </span>
                        <span className="truncate">
                          {selectedCitation.document_name ||
                            `Tables: ${selectedCitation.table_names.join(", ")}`}
                        </span>
                      </div>
                      <div className="flex flex-wrap gap-1.5 text-[10.5px] font-mono text-ink-muted">
                        {selectedCitation.page_number && <span>p.{selectedCitation.page_number}</span>}
                        {selectedCitation.section_heading && (
                          <span>· {selectedCitation.section_heading}</span>
                        )}
                        {selectedCitation.sheet_name && (
                          <span>· {selectedCitation.sheet_name}</span>
                        )}
                        {selectedCitation.row_range && (
                          <span>· {selectedCitation.row_range}</span>
                        )}
                      </div>
                    </div>
                    <p className="text-ink leading-relaxed surface-card p-3 rounded-xl">
                      {selectedCitation.excerpt}
                    </p>
                    {selectedCitation.executed_sql && (
                      <pre className="font-mono text-[10.5px] sql-block p-2.5 rounded-xl overflow-x-auto border">
                        {selectedCitation.executed_sql}
                      </pre>
                    )}
                  </div>
                )}
            </section>
          )}

          {/* SQL Query, Chart & Table Section */}
          {(activeTab === "all" || activeTab === "data") && hasSql && sqlRes && (
            <section className="neu-inset rounded-2xl p-3.5 space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-1.5 text-xs font-semibold text-ink">
                  <Database className="w-3.5 h-3.5 text-brand" />
                  <span>{chartSpec?.title || "Read-Only Analytics Output"}</span>
                </div>
                <div className="flex items-center gap-2">
                  <span className="text-[10.5px] font-mono text-ink-muted tabular-nums">
                    {sqlRes.row_count} row(s) · {sqlRes.execution_ms.toFixed(0)} ms
                  </span>
                  {sqlRes.generated_sql && (
                    <button
                      type="button"
                      onClick={() => handleCopySql(sqlRes.generated_sql || "")}
                      className="px-2 py-0.5 rounded-lg neu-btn-ghost text-[10px] font-mono text-ink-muted hover:text-ink inline-flex items-center gap-1"
                    >
                      {copiedSql ? (
                        <>
                          <Check className="w-3 h-3 text-[var(--chart-positive)]" /> Copied
                        </>
                      ) : (
                        <>
                          <Copy className="w-3 h-3" /> Copy SQL
                        </>
                      )}
                    </button>
                  )}
                </div>
              </div>

              {sqlRes.generated_sql && (
                <pre className="text-[11px] font-mono sql-block p-2.5 rounded-xl overflow-x-auto border">
                  {sqlRes.generated_sql}
                </pre>
              )}

              {chartSpec &&
                chartSpec.x_key &&
                chartSpec.y_keys.length > 0 &&
                chartSpec.chart_type !== "table" && (
                  <div className="h-52 w-full surface-card rounded-xl p-2.5">
                    {chartSpec.chart_type === "line" ? (
                      <ResponsiveContainer width="100%" height="100%">
                        <LineChart data={sqlRes.rows}>
                          <CartesianGrid
                            strokeDasharray="3 3"
                            stroke="var(--border-stone)"
                            vertical={false}
                          />
                          <XAxis
                            dataKey={chartSpec.x_key}
                            tick={{ fontSize: 10.5, fill: "var(--ink-secondary)" }}
                          />
                          <YAxis
                            tickFormatter={formatAxisVal}
                            tick={{ fontSize: 10.5, fill: "var(--ink-secondary)" }}
                          />
                          <Tooltip
                            cursor={{ stroke: "var(--border-strong)", strokeDasharray: "3 3" }}
                            contentStyle={{
                              borderRadius: "8px",
                              border: "1px solid var(--border-stone)",
                              backgroundColor: "var(--bg-surface)",
                              color: "var(--ink-primary)",
                              fontSize: "11.5px",
                            }}
                          />
                          <Line
                            type="linear"
                            dataKey={chartSpec.y_keys[0]}
                            stroke="var(--chart-primary)"
                            strokeWidth={2.25}
                            dot={{ r: 3.5, fill: "var(--chart-primary)" }}
                            isAnimationActive={false}
                          />
                        </LineChart>
                      </ResponsiveContainer>
                    ) : (
                      <SlidingBarChart
                        data={sqlRes.rows.map((r) => ({
                          key: String(r[chartSpec.x_key!] ?? ""),
                          label: String(r[chartSpec.x_key!] ?? ""),
                          value: Number(r[chartSpec.y_keys[0]] ?? 0),
                          rawRow: r,
                        }))}
                        barColor="var(--chart-primary)"
                        metricLabel={chartSpec.y_keys[0]}
                        valueFormat={inferMetricFormat(chartSpec.y_keys[0])}
                        drilldowns={drilldowns}
                      />
                    )}
                  </div>
                )}

              <div className="overflow-x-auto surface-card rounded-xl">
                <table className="min-w-full text-[11px] border-collapse">
                  <thead>
                    <tr className="border-b border-edge bg-subtle text-left text-ink-muted">
                      {sqlRes.columns.map((col) => (
                        <th key={col} className="py-1.5 px-2.5 font-semibold">
                          {col}
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {sqlRes.rows.slice(0, 12).map((row, idx) => (
                      <tr key={idx} className="border-b border-edge/60 last:border-b-0">
                        {sqlRes.columns.map((col) => (
                          <td key={col} className="py-1.5 px-2.5 font-mono tabular-nums text-ink">
                            {String(row[col] ?? "")}
                          </td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>
          )}

          {/* LangGraph Execution Trace Section */}
          {(activeTab === "all" || activeTab === "trace") && trace.length > 0 && (
            <section className="border-t border-edge pt-3">
              <button
                type="button"
                onClick={() => setTraceCollapsed((v) => !v)}
                className="text-xs font-semibold text-ink-muted hover:text-ink inline-flex items-center gap-1.5 transition-colors"
              >
                <GitBranch className="w-3.5 h-3.5 text-brand" />
                Agent Execution Trace ({trace.length} steps)
                {traceCollapsed ? (
                  <ChevronDown className="w-3.5 h-3.5" />
                ) : (
                  <ChevronUp className="w-3.5 h-3.5" />
                )}
              </button>

              {!traceCollapsed && (
                <ol className="mt-2.5 space-y-2 border-l-2 border-edge-strong pl-3">
                  {trace.map((step, i) => (
                    <li key={i} className="text-[11.5px] space-y-0.5">
                      <div className="flex flex-wrap items-center gap-1.5">
                        <span className="font-mono font-semibold text-ink">{step.node}</span>
                        <span className="px-1.5 py-0.5 rounded bg-recessed text-ink-muted text-[10px] font-mono">
                          {step.status}
                        </span>
                        <span className="font-mono text-[10.5px] text-ink-faint tabular-nums">
                          {step.duration_ms.toFixed(1)} ms
                        </span>
                      </div>
                      <div className="text-ink-muted leading-snug">{step.summary}</div>
                    </li>
                  ))}
                </ol>
              )}
            </section>
          )}
        </div>
      )}
    </aside>
  );
}
