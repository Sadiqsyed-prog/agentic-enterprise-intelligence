import { FormEvent, useCallback, useEffect, useId, useState } from "react";
import {
  Database,
  Play,
  ShieldAlert,
  Download,
  Table2,
  BarChart3,
  Cable,
} from "lucide-react";
import {
  Area,
  AreaChart,
  ResponsiveContainer,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
} from "recharts";
import { api, ApiError } from "../lib/api";
import type { AnalyticsOverview, AnalyticsSchema, SqlResultPayload } from "../types/api";
import { SlidingBarChart } from "./SlidingBarChart";
import { AnalyticsConnectorsPanel } from "./AnalyticsConnectorsPanel";

export type AnalyticsSubView = "bi" | "sql-lab" | "connectors";

interface AnalyticsViewProps {
  token: string;
  subView?: AnalyticsSubView;
  onNavigate?: (to: string) => void;
}

function formatAxisCurrency(v: unknown): string {
  const n = Number(v);
  if (Number.isNaN(n)) return String(v ?? "");
  if (Math.abs(n) >= 1_000_000) return `$${(n / 1_000_000).toFixed(1).replace(/\.0$/, "")}M`;
  if (Math.abs(n) >= 1000) return `$${(n / 1000).toFixed(0)}k`;
  return `$${n}`;
}

export type TrendHorizon = "1y" | "3y" | "all" | "yearly";

export function AnalyticsView({ token, subView = "bi", onNavigate }: AnalyticsViewProps) {
  const areaGradId = useId();
  const [overview, setOverview] = useState<AnalyticsOverview | null>(null);
  const [schema, setSchema] = useState<AnalyticsSchema | null>(null);
  const [nlQuestion, setNlQuestion] = useState("Show completed net revenue by region");
  const [queryResult, setQueryResult] = useState<SqlResultPayload | null>(null);
  const [horizon, setHorizon] = useState<TrendHorizon>("all");
  const [localTab, setLocalTab] = useState<AnalyticsSubView>(subView);
  const [running, setRunning] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setLocalTab(subView);
  }, [subView]);

  const activeTab = onNavigate ? subView : localTab;

  const loadAnalytics = useCallback(async () => {
    setLoading(true);
    try {
      const [ov, sc] = await Promise.all([
        api.analyticsOverview(token),
        api.analyticsSchema(token),
      ]);
      setOverview(ov);
      setSchema(sc);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load analytics.");
    } finally {
      setLoading(false);
    }
  }, [token]);

  useEffect(() => {
    void loadAnalytics();
  }, [loadAnalytics]);

  function switchSubView(next: AnalyticsSubView) {
    if (onNavigate) {
      onNavigate(
        next === "bi" ? "/analytics" : next === "sql-lab" ? "/analytics/sql-lab" : "/analytics/connectors"
      );
    } else {
      setLocalTab(next);
    }
  }

  async function runQuestion(qText: string) {
    if (!qText.trim() || running) return;
    setRunning(true);
    setError(null);
    try {
      const res = await api.analyticsQuery(token, qText);
      setQueryResult(res);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Analytics query failed.");
    } finally {
      setRunning(false);
    }
  }

  function handleSubmit(e: FormEvent) {
    e.preventDefault();
    void runQuestion(nlQuestion);
  }

  async function handleExportSql(format: "pdf" | "csv") {
    if (!queryResult || queryResult.status !== "executed") return;
    try {
      const { blob, filename } = await api.exportReport(token, {
        format,
        title: queryResult.chart_spec?.title || "Enterprise Analytics SQL Export",
        question: queryResult.question,
        grounding_status: "grounded",
        generated_sql: queryResult.generated_sql,
        columns: queryResult.columns,
        rows: queryResult.rows,
        citations: [
          {
            citation_id: "SQL1",
            source_type: "sql_analytics",
            document_id: null,
            document_name: null,
            page_number: null,
            section_heading: null,
            sheet_name: null,
            row_range: null,
            chunk_id: null,
            table_names: queryResult.referenced_tables,
            executed_sql: queryResult.generated_sql,
            row_count: queryResult.row_count,
            score: 1.0,
            excerpt: `Read-only SQL query over ${queryResult.referenced_tables.join(", ")}`,
          },
        ],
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
      setError(err instanceof ApiError ? err.message : "Failed to export SQL results.");
    }
  }

  if (loading && !overview) {
    return (
      <div className="space-y-5">
        <div className="h-11 rounded-xl neu-inset animate-pulse w-72" />
        <div className="h-28 rounded-2xl neu-inset animate-pulse" />
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
          <div className="lg:col-span-8 h-72 rounded-2xl neu-inset animate-pulse" />
          <div className="lg:col-span-4 h-72 rounded-2xl neu-inset animate-pulse" />
        </div>
      </div>
    );
  }

  const rawQuarters = Array.isArray(overview?.revenue_by_quarter)
    ? overview.revenue_by_quarter
    : [];
  const uniqueYears = Array.from(
    new Set(rawQuarters.map((r) => String(r.quarter ?? "").slice(0, 4)).filter(Boolean))
  ).sort();
  const spanLabel =
    uniqueYears.length >= 2
      ? `FY${uniqueYears[0]}–FY${uniqueYears[uniqueYears.length - 1]}`
      : uniqueYears.length === 1
        ? `FY${uniqueYears[0]}`
        : "Connected Data";

  const trendSeries = (() => {
    if (horizon === "yearly") {
      return Object.entries(
        rawQuarters.reduce<Record<string, number>>((acc, r) => {
          const yr = String(r.quarter ?? "").slice(0, 4);
          acc[yr] = (acc[yr] ?? 0) + Number(r.net_revenue_usd ?? 0);
          return acc;
        }, {})
      ).map(([yr, total]) => ({
        period: `FY${yr}`,
        net_revenue_usd: Number(total.toFixed(2)),
      }));
    }
    const sliced =
      horizon === "1y"
        ? rawQuarters.slice(-4)
        : horizon === "3y"
          ? rawQuarters.slice(-12)
          : rawQuarters;
    return sliced.map((r) => ({
      period: String(r.quarter ?? "").replace(/^20(\d{2})-(Q\d)$/, "'$1 $2"),
      net_revenue_usd: Number(r.net_revenue_usd ?? 0),
    }));
  })();

  const kpis = overview?.kpis ?? {};
  const kpiCells = [
    {
      label: "Net Revenue",
      val: `$${Number(kpis.completed_net_revenue_usd ?? 0).toLocaleString()}`,
      sub: spanLabel,
    },
    {
      label: "Completed Orders",
      val: String(kpis.completed_orders ?? 0),
      sub: "Fulfilled",
    },
    {
      label: "Avg Discount",
      val: `${kpis.avg_discount_pct ?? 0}%`,
      sub: "Deal variance",
    },
    {
      label: "SLA Rate",
      val: `${kpis.sla_pct ?? 0}%`,
      sub: "Support target",
    },
    {
      label: "Customer CSAT",
      val: `${kpis.avg_csat ?? 0} / 5`,
      sub: "Survey average",
    },
    {
      label: "Active ACV",
      val: `$${Number(kpis.total_acv_usd ?? 0).toLocaleString()}`,
      sub: "Contract book",
    },
  ];

  const recentOrders = Array.isArray(overview?.recent_orders)
    ? overview.recent_orders.slice(0, 8)
    : [];
  const orderCols = recentOrders.length > 0 ? Object.keys(recentOrders[0]).slice(0, 6) : [];

  return (
    <div className="space-y-6 stagger-in">
      {/* Recessed Sub-Navigation Groove */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div
          className="neu-inset inline-flex flex-wrap items-center gap-1 p-1 rounded-xl"
          role="tablist"
          aria-label="Dashboard sections"
        >
          {(
            [
              { id: "bi", label: "KPIs & Charts", Icon: BarChart3 },
              { id: "sql-lab", label: "SQL Explorer", Icon: Database },
              { id: "connectors", label: "Data Sources", Icon: Cable },
            ] as const
          ).map(({ id, label, Icon }) => {
            const active = activeTab === id;
            return (
              <button
                key={id}
                type="button"
                role="tab"
                aria-selected={active}
                onClick={() => switchSubView(id)}
                className={`inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg text-xs transition-all duration-150 ${
                  active
                    ? "neu-pill text-brand font-semibold"
                    : "text-ink-muted hover:text-ink font-medium"
                }`}
              >
                <Icon className="w-3.5 h-3.5" />
                {label}
              </button>
            );
          })}
        </div>

        <span className="text-xs text-ink-faint">
          {overview?.is_synthetic_demo_data ? `${spanLabel} sample dataset` : "Live database"}
        </span>
      </div>

      {error && (
        <div role="alert" className="p-3.5 rounded-xl border status-err text-xs font-medium">
          {error}
        </div>
      )}

      {activeTab === "bi" && (
        <div className="space-y-6">
          {/* Tactile 6-Metric KPI Grid */}
          <section
            aria-label="BI key metrics"
            className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-4"
          >
            {kpiCells.map((cell) => (
              <div key={cell.label} className="surface-card rounded-2xl p-4">
                <div className="text-[11px] font-medium text-ink-muted">{cell.label}</div>
                <div className="mt-1.5 font-display text-xl font-bold font-mono tabular-nums text-ink tracking-tight">
                  {cell.val}
                </div>
                <div className="text-[10.5px] text-ink-faint mt-1">{cell.sub}</div>
              </div>
            ))}
          </section>

          {overview && (
            <>
              {/* Hero Chart Split (8 / 4) */}
              <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-stretch">
                <section className="lg:col-span-8 surface-card rounded-2xl p-5 flex flex-col justify-between">
                  <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
                    <h3 className="font-display text-sm font-bold text-ink">
                      Net Revenue Trend ({spanLabel})
                    </h3>

                    <div
                      className="neu-inset inline-flex items-center gap-0.5 p-1 rounded-xl text-[10.5px]"
                      role="group"
                      aria-label="Time horizon selector"
                    >
                      {(
                        [
                          { id: "1y", label: "1Y" },
                          { id: "3y", label: "3Y" },
                          { id: "all", label: "All" },
                          { id: "yearly", label: "Yearly" },
                        ] as const
                      ).map((opt) => (
                        <button
                          key={opt.id}
                          type="button"
                          onClick={() => setHorizon(opt.id)}
                          className={`px-2.5 py-1 rounded-lg transition-all ${
                            horizon === opt.id
                              ? "neu-pill text-brand font-semibold"
                              : "text-ink-muted hover:text-ink font-medium"
                          }`}
                        >
                          {opt.label}
                        </button>
                      ))}
                    </div>
                  </div>

                  <div className="neu-inset rounded-xl p-3 h-60">
                    <ResponsiveContainer width="100%" height="100%">
                      <AreaChart data={trendSeries}>
                        <defs>
                          <linearGradient id={areaGradId} x1="0" y1="0" x2="0" y2="1">
                            <stop offset="5%" stopColor="var(--chart-primary)" stopOpacity={0.2} />
                            <stop offset="95%" stopColor="var(--chart-primary)" stopOpacity={0.01} />
                          </linearGradient>
                        </defs>
                        <CartesianGrid
                          strokeDasharray="3 3"
                          stroke="var(--border-stone)"
                          vertical={false}
                        />
                        <XAxis
                          dataKey="period"
                          interval={horizon === "all" && trendSeries.length > 12 ? 3 : 0}
                          tick={{ fontSize: 10.5, fill: "var(--ink-secondary)" }}
                        />
                        <YAxis
                          tickFormatter={formatAxisCurrency}
                          tick={{ fontSize: 11, fill: "var(--ink-secondary)" }}
                        />
                        <Tooltip
                          cursor={{ stroke: "var(--border-strong)", strokeDasharray: "3 3" }}
                          contentStyle={{
                            borderRadius: "10px",
                            border: "1px solid var(--border-stone)",
                            backgroundColor: "var(--bg-surface)",
                            color: "var(--ink-primary)",
                            fontSize: "12px",
                          }}
                        />
                        <Area
                          type="linear"
                          dataKey="net_revenue_usd"
                          stroke="var(--chart-primary)"
                          strokeWidth={2.2}
                          fill={`url(#${areaGradId})`}
                          dot={{ r: 2.5, fill: "var(--chart-primary)", strokeWidth: 0 }}
                          activeDot={{
                            r: 4.5,
                            fill: "var(--chart-primary)",
                            stroke: "var(--bg-surface)",
                            strokeWidth: 2,
                          }}
                          isAnimationActive={false}
                        />
                      </AreaChart>
                    </ResponsiveContainer>
                  </div>
                </section>

                <section className="lg:col-span-4 surface-card rounded-2xl p-5 flex flex-col justify-between">
                  <div className="flex items-center justify-between gap-2 mb-3">
                    <h3 className="font-display text-sm font-bold text-ink">By Region</h3>
                    <span className="text-[11px] text-ink-faint">Click bar</span>
                  </div>
                  <div className="neu-inset rounded-xl p-3 h-60">
                    <SlidingBarChart
                      data={overview.revenue_by_region.map((r) => ({
                        key: String(r.region ?? ""),
                        label: String(r.region ?? ""),
                        value: Number(r.net_revenue_usd ?? 0),
                        rawRow: r,
                      }))}
                      barColor="var(--chart-secondary)"
                      metricLabel="Net Revenue"
                      valueFormat="usd"
                      drilldowns={overview.bar_drilldowns}
                      drilldownPrefix="region"
                    />
                  </div>
                </section>
              </div>

              {/* Secondary Splits (6 / 6) */}
              <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
                <section className="surface-card rounded-2xl p-5">
                  <div className="flex items-center justify-between gap-2 mb-3">
                    <h3 className="font-display text-sm font-bold text-ink">By Product Line</h3>
                    <span className="text-[11px] text-ink-faint">Click bar</span>
                  </div>
                  <div className="neu-inset rounded-xl p-3 h-56">
                    <SlidingBarChart
                      data={overview.revenue_by_product.map((r) => ({
                        key: String(r.sku ?? ""),
                        label: String(r.sku ?? ""),
                        value: Number(r.net_revenue_usd ?? 0),
                        rawRow: r,
                      }))}
                      barColor="var(--chart-tertiary)"
                      metricLabel="Net Revenue"
                      valueFormat="usd"
                      drilldowns={overview.bar_drilldowns}
                      drilldownPrefix="sku"
                    />
                  </div>
                </section>

                <section className="surface-card rounded-2xl p-5">
                  <div className="flex items-center justify-between gap-2 mb-3">
                    <h3 className="font-display text-sm font-bold text-ink">
                      SLA Rate (%) by Priority
                    </h3>
                    <span className="text-[11px] text-ink-faint">Click bar</span>
                  </div>
                  <div className="neu-inset rounded-xl p-3 h-56">
                    <SlidingBarChart
                      data={overview.sla_by_priority.map((r) => ({
                        key: String(r.priority ?? ""),
                        label: String(r.priority ?? ""),
                        value: Number(r.sla_pct ?? 0),
                        rawRow: r,
                      }))}
                      barColor="var(--chart-positive)"
                      metricLabel="SLA Compliance"
                      valueFormat="pct"
                      drilldowns={overview.bar_drilldowns}
                      drilldownPrefix="priority"
                      yDomainMax={100}
                    />
                  </div>
                </section>
              </div>

              {/* Sculpted Recent Orders Table */}
              {recentOrders.length > 0 && (
                <section className="surface-card rounded-2xl overflow-hidden">
                  <div className="px-5 py-3.5 border-b border-edge flex items-center justify-between">
                    <h3 className="font-display text-sm font-bold text-ink">Recent Orders</h3>
                    <span className="text-[11px] text-ink-faint">
                      Latest {recentOrders.length} orders
                    </span>
                  </div>
                  <div className="overflow-x-auto">
                    <table className="min-w-full text-xs border-collapse">
                      <thead>
                        <tr className="border-b border-edge text-left text-ink-muted">
                          {orderCols.map((col) => (
                            <th key={col} className="py-2.5 px-4 font-semibold whitespace-nowrap">
                              {col}
                            </th>
                          ))}
                        </tr>
                      </thead>
                      <tbody>
                        {recentOrders.map((row, idx) => (
                          <tr
                            key={idx}
                            className="border-b border-edge/60 last:border-b-0 hover:bg-subtle/60"
                          >
                            {orderCols.map((col) => (
                              <td
                                key={col}
                                className="py-2.5 px-4 font-mono tabular-nums text-ink whitespace-nowrap"
                              >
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
            </>
          )}
        </div>
      )}

      {activeTab === "sql-lab" && (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
          {/* Schema Browser Left */}
          <aside className="lg:col-span-4 surface-card rounded-2xl p-4 space-y-2.5 lg:max-h-[calc(100dvh-13rem)] lg:overflow-y-auto">
            <div className="flex items-center gap-2 text-sm font-bold text-ink pb-1">
              <Table2 className="w-4 h-4 text-brand" />
              <span className="font-display">Available Tables</span>
            </div>
            {schema?.tables.map((t) => (
              <button
                key={t.table_name}
                type="button"
                onClick={() => {
                  const q = `SELECT * FROM ${t.table_name} LIMIT 15`;
                  setNlQuestion(q);
                  void runQuestion(q);
                }}
                className="neu-btn-ghost w-full text-left p-3 rounded-xl"
              >
                <div className="flex items-center justify-between text-xs font-mono font-semibold text-ink">
                  <span>{t.table_name}</span>
                  <span className="text-[10.5px] font-normal text-ink-faint">
                    {t.columns.length} cols
                  </span>
                </div>
                <p className="text-[11px] text-ink-muted mt-0.5 line-clamp-2">{t.description}</p>
              </button>
            ))}
          </aside>

          {/* Clean Query Runner Right */}
          <div className="lg:col-span-8 surface-card rounded-2xl p-5 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h3 className="font-display text-sm font-bold text-ink">
                Ask or Run Read-Only SQL
              </h3>
              {schema && (
                <span className="text-[11px] text-ink-faint">Max {schema.max_rows} rows</span>
              )}
            </div>

            <form onSubmit={handleSubmit} className="flex gap-2.5">
              <input
                type="text"
                value={nlQuestion}
                onChange={(e) => setNlQuestion(e.target.value)}
                placeholder="Ask a data question or enter a SELECT query..."
                aria-label="Safe NL-to-SQL input"
                className="neu-inset flex-1 px-4 py-2.5 text-sm rounded-xl text-ink focus:outline-none focus:ring-2 focus:ring-brand/40"
              />
              <button
                type="submit"
                disabled={running}
                className="neu-btn-primary px-4 py-2.5 rounded-xl bg-brand hover:bg-brand-hover disabled:opacity-50 text-on-brand text-xs font-semibold inline-flex items-center gap-1.5"
              >
                <Play className="w-3.5 h-3.5" />
                {running ? "Running..." : "Run"}
              </button>
            </form>

            {schema && (
              <div className="flex flex-wrap gap-2">
                {schema.sample_questions.map((sq) => (
                  <button
                    key={sq}
                    type="button"
                    onClick={() => {
                      setNlQuestion(sq);
                      void runQuestion(sq);
                    }}
                    className="neu-btn-ghost text-xs px-3 py-1.5 rounded-xl text-ink-muted hover:text-ink"
                  >
                    {sq}
                  </button>
                ))}
              </div>
            )}

            {queryResult && (
              <div className="space-y-3 pt-3 border-t border-edge">
                {queryResult.status !== "executed" ? (
                  <div className="p-3.5 rounded-xl border status-err text-xs flex items-start gap-2.5">
                    <ShieldAlert className="w-4 h-4 shrink-0 mt-0.5" />
                    <div>
                      <div className="font-semibold">{queryResult.status}</div>
                      <div className="mt-0.5">{queryResult.refusal_reason}</div>
                    </div>
                  </div>
                ) : (
                  <>
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="text-xs font-mono text-ink-faint tabular-nums">
                        {queryResult.row_count} row(s) · {queryResult.execution_ms.toFixed(0)} ms
                      </span>
                      <div className="flex gap-2">
                        <button
                          type="button"
                          onClick={() => void handleExportSql("pdf")}
                          className="neu-btn-ghost text-xs px-3 py-1.5 rounded-xl text-ink inline-flex items-center gap-1"
                        >
                          <Download className="w-3.5 h-3.5" />
                          PDF
                        </button>
                        <button
                          type="button"
                          onClick={() => void handleExportSql("csv")}
                          className="neu-btn-ghost text-xs px-3 py-1.5 rounded-xl text-ink inline-flex items-center gap-1"
                        >
                          <Download className="w-3.5 h-3.5" />
                          CSV
                        </button>
                      </div>
                    </div>
                    {queryResult.generated_sql && (
                      <pre className="text-xs font-mono sql-block p-3.5 rounded-xl overflow-x-auto border">
                        {queryResult.generated_sql}
                      </pre>
                    )}
                    <div className="neu-inset overflow-x-auto rounded-xl">
                      <table className="min-w-full text-xs border-collapse">
                        <thead>
                          <tr className="border-b border-edge text-left text-ink-muted">
                            {queryResult.columns.map((c) => (
                              <th key={c} className="py-2.5 px-3 font-semibold">
                                {c}
                              </th>
                            ))}
                          </tr>
                        </thead>
                        <tbody>
                          {queryResult.rows.map((row, i) => (
                            <tr
                              key={i}
                              className="border-b border-edge/50 last:border-b-0 hover:bg-surface/60"
                            >
                              {queryResult.columns.map((c) => (
                                <td key={c} className="py-2 px-3 font-mono tabular-nums text-ink">
                                  {String(row[c] ?? "")}
                                </td>
                              ))}
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  </>
                )}
              </div>
            )}
          </div>
        </div>
      )}

      {activeTab === "connectors" && (
        <AnalyticsConnectorsPanel
          token={token}
          schema={schema}
          onRefreshOverview={loadAnalytics}
          onNavigate={onNavigate}
        />
      )}
    </div>
  );
}
