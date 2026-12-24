import { FormEvent, useId, useEffect, useState } from "react";
import {
  ArrowRight,
  FileStack,
  MessageSquare,
  Send,
  UploadCloud,
} from "lucide-react";
import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { api, ApiError } from "../lib/api";
import type {
  AnalyticsOverview,
  ChatSessionSummary,
  DocumentItem,
  EvaluationRunItem,
  HealthStatus,
  User,
} from "../types/api";
import { SlidingBarChart } from "./SlidingBarChart";

interface OverviewViewProps {
  token: string;
  user: User;
  onNavigate: (to: string) => void;
}

function formatAxisCurrency(v: unknown): string {
  const n = Number(v);
  if (Number.isNaN(n)) return String(v ?? "");
  if (Math.abs(n) >= 1_000_000) return `$${(n / 1_000_000).toFixed(1).replace(/\.0$/, "")}M`;
  if (Math.abs(n) >= 1000) return `$${(n / 1000).toFixed(0)}k`;
  return `$${n}`;
}

export function OverviewView({ token, user, onNavigate }: OverviewViewProps) {
  const areaGradId = useId();
  const [overview, setOverview] = useState<AnalyticsOverview | null>(null);
  const [health, setHealth] = useState<HealthStatus | null>(null);
  const [sessions, setSessions] = useState<ChatSessionSummary[]>([]);
  const [docs, setDocs] = useState<DocumentItem[]>([]);
  const [latestEval, setLatestEval] = useState<EvaluationRunItem | null>(null);
  const [quickPrompt, setQuickPrompt] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    Promise.all([
      api.analyticsOverview(token),
      api.health(),
      api.listSessions(token).catch(() => []),
      api.listDocuments(token).catch(() => []),
      api.latestEvaluation(token).catch(() => null),
    ])
      .then(([ov, h, sess, d, ev]) => {
        if (!cancelled) {
          setOverview(ov);
          setHealth(h);
          setSessions(Array.isArray(sess) ? sess.slice(0, 5) : []);
          setDocs(Array.isArray(d) ? d.slice(0, 4) : []);
          setLatestEval(ev && typeof ev === "object" && "metrics_json" in ev ? ev : null);
        }
      })
      .catch((err) => {
        if (!cancelled) {
          setError(err instanceof ApiError ? err.message : "Failed to load overview metrics.");
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [token]);

  function handleQuickAsk(e: FormEvent) {
    e.preventDefault();
    const q = quickPrompt.trim();
    if (!q) {
      onNavigate("/intelligence");
      return;
    }
    onNavigate(`/intelligence?q=${encodeURIComponent(q)}`);
  }

  if (loading) {
    return (
      <div className="space-y-6">
        <div className="h-16 rounded-2xl neu-inset animate-pulse" />
        <div className="h-28 rounded-2xl neu-inset animate-pulse" />
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
          <div className="lg:col-span-7 h-72 rounded-2xl neu-inset animate-pulse" />
          <div className="lg:col-span-5 h-72 rounded-2xl neu-inset animate-pulse" />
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
        : "Current";

  const chartSeries = rawQuarters.map((r) => ({
    period: String(r.quarter ?? "").replace(/^20(\d{2})-(Q\d)$/, "'$1 $2"),
    net_revenue_usd: Number(r.net_revenue_usd ?? 0),
  }));

  const latestQuarterVal =
    chartSeries.length > 0 ? chartSeries[chartSeries.length - 1].net_revenue_usd : 0;
  const prevQuarterVal =
    chartSeries.length > 1 ? chartSeries[chartSeries.length - 2].net_revenue_usd : 0;
  const qoqDeltaPct =
    prevQuarterVal > 0 ? ((latestQuarterVal - prevQuarterVal) / prevQuarterVal) * 100 : null;

  const kpis = overview?.kpis ?? {};
  const evalMetrics = latestEval?.metrics_json;

  return (
    <div className="space-y-6 stagger-in">
      {/* Calm Greeting & Recessed Ask Well */}
      <section className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
        <div>
          <h2 className="font-display text-xl sm:text-2xl font-bold text-ink tracking-tight">
            {`Welcome back, ${user.full_name}`}
          </h2>
          <p className="text-xs sm:text-[13px] text-ink-muted mt-0.5">
            Key business metrics, recent documents, and verified answers in one place.
          </p>
        </div>

        <form onSubmit={handleQuickAsk} className="flex gap-2.5 w-full lg:w-[430px] shrink-0">
          <input
            type="text"
            value={quickPrompt}
            onChange={(e) => setQuickPrompt(e.target.value)}
            placeholder="Ask a question across your files & data..."
            aria-label="Quick launch question"
            className="neu-inset flex-1 px-4 py-2.5 text-xs sm:text-sm rounded-xl text-ink placeholder:text-ink-faint focus:outline-none focus:ring-2 focus:ring-brand/40"
          />
          <button
            type="submit"
            className="neu-btn-primary px-4 py-2.5 rounded-xl bg-brand hover:bg-brand-hover text-on-brand text-xs font-semibold inline-flex items-center gap-1.5 shrink-0"
          >
            <Send className="w-3.5 h-3.5" />
            Ask
          </button>
        </form>
      </section>

      {error && (
        <div role="alert" className="p-3.5 rounded-xl border status-err text-xs font-medium">
          {error}
        </div>
      )}

      {/* Tactile 4-KPI Extruded Island Strip */}
      <section aria-label="Key metrics" className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-5">
        <button
          type="button"
          onClick={() => onNavigate("/analytics")}
          className="surface-card rounded-2xl p-5 text-left hover:brightness-[1.01] active:translate-y-0.5 transition-all group"
        >
          <div className="text-xs font-medium text-ink-muted">Total Revenue</div>
          <div className="mt-2 font-display text-2xl font-bold font-mono tabular-nums text-ink tracking-tight">
            ${Number(kpis.completed_net_revenue_usd ?? 0).toLocaleString()}
          </div>
          <div className="mt-2 text-[11px] text-ink-faint flex items-center justify-between gap-2">
            <span className="truncate">
              {kpis.completed_orders ?? 0} orders ({spanLabel})
            </span>
            {qoqDeltaPct !== null && (
              <span
                className={`font-mono font-semibold shrink-0 ${
                  qoqDeltaPct >= 0 ? "text-[var(--chart-positive)]" : "text-[var(--err-ink)]"
                }`}
              >
                {qoqDeltaPct >= 0 ? "+" : ""}
                {qoqDeltaPct.toFixed(1)}% QoQ
              </span>
            )}
          </div>
        </button>

        <button
          type="button"
          onClick={() => onNavigate("/analytics")}
          className="surface-card rounded-2xl p-5 text-left hover:brightness-[1.01] active:translate-y-0.5 transition-all group"
        >
          <div className="text-xs font-medium text-ink-muted">SLA Compliance</div>
          <div className="mt-2 font-display text-2xl font-bold font-mono tabular-nums text-ink tracking-tight">
            {kpis.sla_pct ?? 0}%
          </div>
          <div className="mt-2 text-[11px] text-ink-faint flex items-center justify-between gap-2">
            <span>Customer satisfaction {kpis.avg_csat ?? 0} / 5.0</span>
            <ArrowRight className="w-3.5 h-3.5 text-ink-faint group-hover:text-brand transition-colors" />
          </div>
        </button>

        <button
          type="button"
          onClick={() => onNavigate("/knowledge")}
          className="surface-card rounded-2xl p-5 text-left hover:brightness-[1.01] active:translate-y-0.5 transition-all group"
        >
          <div className="text-xs font-medium text-ink-muted">Uploaded Documents</div>
          <div className="mt-2 font-display text-2xl font-bold font-mono tabular-nums text-ink tracking-tight">
            {health?.document_count ?? docs.length} Files
          </div>
          <div className="mt-2 text-[11px] text-ink-faint flex items-center justify-between gap-2">
            <span>{health?.chunk_count ?? 0} indexed sections</span>
            <span className="text-brand font-semibold group-hover:underline">Upload</span>
          </div>
        </button>

        <button
          type="button"
          onClick={() => onNavigate("/quality")}
          className="surface-card rounded-2xl p-5 text-left hover:brightness-[1.01] active:translate-y-0.5 transition-all group"
        >
          <div className="text-xs font-medium text-ink-muted">Citation Trust Score</div>
          <div className="mt-2 font-display text-2xl font-bold font-mono tabular-nums text-ink tracking-tight">
            {evalMetrics
              ? `${(evalMetrics.citation_grounding_rate * 100).toFixed(0)}% Grounded`
              : "Verified"}
          </div>
          <div className="mt-2 text-[11px] text-ink-faint flex items-center justify-between gap-2">
            <span>Read-only SQL protection active</span>
            <ArrowRight className="w-3.5 h-3.5 text-ink-faint group-hover:text-brand transition-colors" />
          </div>
        </button>
      </section>

      {/* Main Clean Split */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-stretch stagger-in-delay-1">
        {/* Left 7 Cols: Sculpted Revenue Trajectory + Uploaded Files */}
        <div className="lg:col-span-7 space-y-6 flex flex-col">
          {overview && (
            <section className="surface-card rounded-2xl p-5 flex-1 flex flex-col gap-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h3 className="font-display text-sm font-bold text-ink">
                    Revenue Over Time ({spanLabel})
                  </h3>
                  <p className="text-xs text-ink-muted mt-0.5">
                    Latest quarter: ${latestQuarterVal.toLocaleString()}
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() => onNavigate("/analytics")}
                  className="neu-btn-ghost px-3 py-1.5 rounded-xl text-xs font-semibold text-brand inline-flex items-center gap-1"
                >
                  Open Dashboard
                  <ArrowRight className="w-3.5 h-3.5" />
                </button>
              </div>

              <div className="neu-inset rounded-xl p-3 flex-1 min-h-[235px]">
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart data={chartSeries}>
                    <defs>
                      <linearGradient id={areaGradId} x1="0" y1="0" x2="0" y2="1">
                        <stop offset="5%" stopColor="var(--chart-primary)" stopOpacity={0.2} />
                        <stop offset="95%" stopColor="var(--chart-primary)" stopOpacity={0.01} />
                      </linearGradient>
                    </defs>
                    <CartesianGrid strokeDasharray="3 3" stroke="var(--border-stone)" vertical={false} />
                    <XAxis
                      dataKey="period"
                      interval={chartSeries.length > 12 ? 3 : 0}
                      tick={{ fontSize: 10.5, fill: "var(--ink-secondary)" }}
                    />
                    <YAxis
                      tickFormatter={formatAxisCurrency}
                      tick={{ fontSize: 10.5, fill: "var(--ink-secondary)" }}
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
                      dot={{ r: 2.2, fill: "var(--chart-primary)", strokeWidth: 0 }}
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
          )}

          {/* Sculpted Recent Files */}
          <section className="surface-card rounded-2xl p-5 space-y-3">
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <FileStack className="w-4 h-4 text-brand" />
                <h3 className="font-display text-sm font-bold text-ink">Recent Files</h3>
              </div>
              <button
                type="button"
                onClick={() => onNavigate("/knowledge")}
                className="neu-btn-ghost px-3 py-1.5 rounded-xl text-xs font-semibold text-brand inline-flex items-center gap-1"
              >
                <UploadCloud className="w-3.5 h-3.5" />
                Upload or Manage
              </button>
            </div>

            {docs.length === 0 ? (
              <div className="neu-inset rounded-xl py-6 text-center text-xs text-ink-faint">
                No files uploaded yet.
              </div>
            ) : (
              <div className="neu-inset rounded-xl p-1.5 divide-y divide-edge">
                {docs.map((doc) => (
                  <button
                    key={doc.id}
                    type="button"
                    onClick={() => onNavigate(`/knowledge?doc=${encodeURIComponent(doc.id)}`)}
                    className="w-full py-2.5 px-3 flex items-center justify-between gap-3 text-left hover:bg-surface/60 rounded-lg transition-colors"
                  >
                    <span className="text-xs font-medium text-ink truncate">{doc.filename}</span>
                    <span className="text-[11px] font-mono text-ink-faint uppercase shrink-0">
                      {doc.file_ext.replace(".", "")}
                    </span>
                  </button>
                ))}
              </div>
            )}
          </section>
        </div>

        {/* Right 5 Cols: Regional Breakdown & Recent Questions */}
        <div className="lg:col-span-5 space-y-6 flex flex-col">
          {overview && (
            <section className="surface-card rounded-2xl p-5">
              <div className="flex items-center justify-between gap-2 mb-3">
                <h3 className="font-display text-sm font-bold text-ink">Revenue by Region</h3>
                <span className="text-[11px] text-ink-faint">Click bar for trend</span>
              </div>
              <div className="neu-inset rounded-xl p-3 h-52">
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
          )}

          <section className="surface-card rounded-2xl p-5 space-y-3 flex-1">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <MessageSquare className="w-4 h-4 text-brand" />
                <h3 className="font-display text-sm font-bold text-ink">Recent Questions</h3>
              </div>
              <button
                type="button"
                onClick={() => onNavigate("/intelligence")}
                className="neu-btn-ghost px-3 py-1 rounded-xl text-xs font-semibold text-brand"
              >
                Ask AI
              </button>
            </div>

            {sessions.length === 0 ? (
              <div className="neu-inset rounded-xl py-6 text-center text-xs text-ink-faint">
                No saved questions yet. Ask one above.
              </div>
            ) : (
              <div className="neu-inset rounded-xl p-1.5 divide-y divide-edge">
                {sessions.map((s) => (
                  <button
                    key={s.id}
                    type="button"
                    onClick={() =>
                      onNavigate(`/intelligence?session=${encodeURIComponent(s.id)}`)
                    }
                    className="w-full text-left py-2.5 px-3 rounded-lg hover:bg-surface/60 flex items-center justify-between gap-2 transition-colors"
                  >
                    <span className="text-xs text-ink truncate">{s.title}</span>
                    <ArrowRight className="w-3.5 h-3.5 text-ink-faint shrink-0" />
                  </button>
                ))}
              </div>
            )}
          </section>
        </div>
      </div>
    </div>
  );
}
