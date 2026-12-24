import { useEffect, useState } from "react";
import { ArrowRight, CheckCircle2, RefreshCw } from "lucide-react";
import { api } from "../lib/api";
import type { AnalyticsSchema, HealthStatus } from "../types/api";

interface AnalyticsConnectorsPanelProps {
  token: string;
  schema: AnalyticsSchema | null;
  onRefreshOverview: () => Promise<void>;
  onNavigate?: (to: string) => void;
}

const WORKFLOW_FIT = [
  {
    team: "Sales & Deal Desk",
    summary: "Check pricing rules, discount thresholds, and regional performance before deals.",
    action: "Open Ask AI",
    route: "/intelligence",
  },
  {
    team: "Finance & Operations",
    summary: "Track quarterly revenue trends and run safe read-only data queries.",
    action: "Open SQL Explorer",
    route: "/analytics/sql-lab",
  },
  {
    team: "Product & Engineering",
    summary: "Search specs, Excel reports, and support SLAs with page/row citations.",
    action: "Open Documents",
    route: "/knowledge",
  },
  {
    team: "Security & Compliance",
    summary: "Verify answer grounding accuracy, SQL safety, and user audit trails.",
    action: "Open System",
    route: "/quality",
  },
];

export function AnalyticsConnectorsPanel({
  token,
  schema,
  onRefreshOverview,
  onNavigate,
}: AnalyticsConnectorsPanelProps) {
  const [health, setHealth] = useState<HealthStatus | null>(null);
  const [syncing, setSyncing] = useState(false);
  const [lastSyncedAt, setLastSyncedAt] = useState<string>("");

  async function syncNow() {
    setSyncing(true);
    try {
      const [h] = await Promise.all([api.health(), onRefreshOverview()]);
      setHealth(h);
      setLastSyncedAt(new Date().toLocaleTimeString());
    } finally {
      setSyncing(false);
    }
  }

  useEffect(() => {
    void syncNow();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [token]);

  return (
    <div className="space-y-6">
      {/* Quiet Status Summary Bar */}
      <section className="kpi-band rounded-2xl overflow-hidden">
        <div className="px-5 py-3.5 border-b border-edge flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="font-display text-sm font-semibold text-ink">
              Connected Data Engine
            </h2>
            <p className="text-xs text-ink-muted">
              Supports SQLite demo store or live PostgreSQL without changing the UI.
            </p>
          </div>
          <button
            type="button"
            disabled={syncing}
            onClick={() => void syncNow()}
            className="px-3.5 py-1.5 rounded-xl neu-btn-ghost text-xs font-medium text-ink inline-flex items-center gap-1.5 disabled:opacity-60"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${syncing ? "animate-spin" : ""}`} />
            {syncing ? "Checking..." : "Refresh"}
          </button>
        </div>

        <div className="grid grid-cols-2 sm:grid-cols-4 divide-y sm:divide-y-0 sm:divide-x divide-edge text-xs">
          <div className="p-4">
            <div className="text-ink-faint">Status</div>
            <div className="mt-1 font-semibold text-[var(--chart-positive)] inline-flex items-center gap-1.5">
              <CheckCircle2 className="w-3.5 h-3.5" />
              {health?.analytics_db_connected ? "Connected" : "Checking"}
            </div>
          </div>
          <div className="p-4">
            <div className="text-ink-faint">Database</div>
            <div className="mt-1 font-mono font-semibold text-ink">
              {health?.database_dialect ?? "sqlite"}
            </div>
          </div>
          <div className="p-4">
            <div className="text-ink-faint">Indexed Corpus</div>
            <div className="mt-1 font-mono font-semibold text-ink tabular-nums">
              {health?.document_count ?? 0} files · {schema?.tables.length ?? 0} tables
            </div>
          </div>
          <div className="p-4">
            <div className="text-ink-faint">Last Checked</div>
            <div className="mt-1 font-mono text-ink tabular-nums">{lastSyncedAt || "Just now"}</div>
          </div>
        </div>
      </section>

      {/* Clean 2-Column Split: Tables + Team Use Cases */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <section className="lg:col-span-5 surface-card rounded-2xl p-5 space-y-3">
          <h3 className="font-display text-sm font-semibold text-ink">Readable Data Tables</h3>
          <div className="divide-y divide-edge">
            {schema?.tables.map((t) => (
              <div key={t.table_name} className="py-2.5">
                <div className="flex items-center justify-between text-xs font-mono font-semibold text-ink">
                  <span>{t.table_name}</span>
                  <span className="text-[11px] font-normal text-ink-faint">
                    {t.columns.length} columns
                  </span>
                </div>
                <p className="text-xs text-ink-muted mt-0.5">{t.description}</p>
              </div>
            ))}
          </div>
        </section>

        <section className="lg:col-span-7 surface-card rounded-2xl p-5 space-y-3">
          <h3 className="font-display text-sm font-semibold text-ink">
            Team Workflows (Enterprise Fit)
          </h3>
          <div className="divide-y divide-edge">
            {WORKFLOW_FIT.map((item) => (
              <div
                key={item.team}
                className="py-3 flex flex-col sm:flex-row sm:items-center justify-between gap-2"
              >
                <div className="min-w-0">
                  <div className="text-xs font-semibold text-ink">{item.team}</div>
                  <div className="text-xs text-ink-muted mt-0.5">{item.summary}</div>
                </div>
                {onNavigate && (
                  <button
                    type="button"
                    onClick={() => onNavigate(item.route)}
                    className="text-xs font-medium text-brand hover:underline inline-flex items-center gap-1 shrink-0"
                  >
                    {item.action}
                    <ArrowRight className="w-3.5 h-3.5" />
                  </button>
                )}
              </div>
            ))}
          </div>
        </section>
      </div>

      {/* Collapsible Developer Note */}
      <details className="surface-card rounded-2xl px-5 py-4 text-xs text-ink-muted">
        <summary className="cursor-pointer font-medium text-ink select-none">
          Developer setup: connect a live PostgreSQL database
        </summary>
        <p className="mt-2.5 leading-relaxed">
          Set <code className="font-mono text-ink">DATABASE_URL</code>,{" "}
          <code className="font-mono text-ink">ANALYTICS_DATABASE_URL</code> (read-only role), and{" "}
          <code className="font-mono text-ink">SEED_DEMO_DATA=false</code> in your backend{" "}
          <code className="font-mono text-ink">.env</code>, then run migrations.
        </p>
      </details>
    </div>
  );
}
