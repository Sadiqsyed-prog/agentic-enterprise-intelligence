import { useEffect, useState } from "react";
import { Play, CheckCircle2, XCircle } from "lucide-react";
import { api, ApiError } from "../lib/api";
import type { EvaluationRunItem, HealthStatus, LocalLlmStatus, RoleType } from "../types/api";

interface EvaluationViewProps {
  token: string;
  userRole: RoleType;
}

export function EvaluationView({ token, userRole }: EvaluationViewProps) {
  const [health, setHealth] = useState<HealthStatus | null>(null);
  const [localLlm, setLocalLlm] = useState<LocalLlmStatus | null>(null);
  const [latestRun, setLatestRun] = useState<EvaluationRunItem | null>(null);
  const [running, setRunning] = useState(false);
  const [switching, setSwitching] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const canRun = userRole === "admin" || userRole === "analyst";
  const isAdmin = userRole === "admin";

  useEffect(() => {
    async function load() {
      try {
        const [h, ev, loc] = await Promise.all([
          api.health(),
          api.latestEvaluation(token),
          api.localLlmStatus().catch(() => null),
        ]);
        setHealth(h);
        setLatestRun(ev && typeof ev === "object" && "metrics_json" in ev ? ev : null);
        setLocalLlm(loc);
      } catch (err) {
        setError(err instanceof ApiError ? err.message : "Failed to load system status.");
      }
    }
    void load();
  }, [token]);

  async function handleSwitchProvider(
    provider: "deterministic_offline" | "gemini" | "openai_compatible" | "local_ollama"
  ) {
    setSwitching(true);
    setError(null);
    try {
      await api.switchRuntimeLlm(token, provider);
      const updated = await api.health();
      setHealth(updated);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to switch AI provider.");
    } finally {
      setSwitching(false);
    }
  }

  async function handleRunBenchmark() {
    setRunning(true);
    setError(null);
    try {
      const res = await api.runEvaluation(token);
      setLatestRun(res);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Benchmark run failed.");
    } finally {
      setRunning(false);
    }
  }

  return (
    <div className="space-y-6 stagger-in">
      {/* Calm Model & Runtime Summary */}
      <section className="surface-card rounded-2xl p-5 space-y-4">
        <div className="flex items-center justify-between flex-wrap gap-3">
          <div>
            <h2 className="font-display text-sm font-semibold text-ink">AI Model &amp; Runtime</h2>
            <p className="text-xs text-ink-muted mt-0.5">
              Active inference engine, database connection, and local Ollama status
            </p>
          </div>
          {health && (
            <span
              className={`px-2.5 py-0.5 rounded-full text-xs font-medium border ${
                health.status === "ok" ? "status-ok" : "status-warn"
              }`}
            >
              {health.status === "ok" ? "Healthy" : health.status}
            </span>
          )}
        </div>

        {health && (
          <div className="grid grid-cols-2 md:grid-cols-4 gap-3.5 text-xs">
            <div className="p-3.5 rounded-xl neu-inset">
              <div className="text-ink-faint">Database</div>
              <div className="mt-1 font-mono font-semibold text-ink">{health.database_dialect}</div>
            </div>
            <div className="p-3.5 rounded-xl neu-inset">
              <div className="text-ink-faint">Model</div>
              <div className="mt-1 font-mono font-semibold text-ink truncate">
                {health.llm_model}
              </div>
            </div>
            <div className="p-3.5 rounded-xl neu-inset">
              <div className="text-ink-faint">Mode</div>
              <div className="mt-1 font-mono font-semibold text-ink truncate">
                {health.llm_provider}
              </div>
            </div>
            <div className="p-3.5 rounded-xl neu-inset">
              <div className="text-ink-faint">Indexed Files</div>
              <div className="mt-1 font-mono font-semibold text-ink tabular-nums">
                {health.document_count} files · {health.chunk_count} sections
              </div>
            </div>
          </div>
        )}

        <div className="pt-3.5 border-t border-edge flex flex-col lg:flex-row lg:items-center justify-between gap-3 text-xs">
          <div>
            <span className="font-medium text-ink">Local LLM (Ollama): </span>
            <span
              className={localLlm?.reachable ? "text-[var(--chart-positive)]" : "text-ink-faint"}
            >
              {localLlm?.reachable
                ? `Connected (${localLlm.installed_models.length} model ready)`
                : `Not running on 127.0.0.1:11434 (recommended: ${localLlm?.recommended_6gb_model ?? "qwen3.5:4b"})`}
            </span>
          </div>

          {isAdmin && health && (
            <div className="inline-flex flex-wrap items-center gap-2 shrink-0">
              {(
                [
                  { id: "gemini", label: "Gemini Cloud" },
                  { id: "local_ollama", label: "Local Ollama" },
                  { id: "deterministic_offline", label: "Offline Fallback" },
                ] as const
              ).map((p) => (
                <button
                  key={p.id}
                  type="button"
                  disabled={switching}
                  onClick={() => void handleSwitchProvider(p.id)}
                  className={`px-3 py-1.5 rounded-xl text-[11px] font-medium transition-all ${
                    health.llm_provider === p.id
                      ? "neu-btn-primary font-semibold"
                      : "neu-btn-ghost text-ink"
                  }`}
                >
                  {p.label}
                </button>
              ))}
            </div>
          )}
        </div>
      </section>

      {error && (
        <div role="alert" className="p-3.5 rounded-lg border status-err text-xs font-medium">
          {error}
        </div>
      )}

      {/* Calm Quality Checks */}
      <section className="surface-card rounded-2xl p-5 space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div>
            <h2 className="font-display text-sm font-semibold text-ink">
              Quality &amp; Safety Checks
            </h2>
            <p className="text-xs text-ink-muted mt-0.5">
              Tests citation grounding, zero-fabrication, and read-only SQL rules
            </p>
          </div>

          {canRun && (
            <button
              type="button"
              disabled={running}
              onClick={() => void handleRunBenchmark()}
              className="px-4 py-2 rounded-xl neu-btn-primary active:scale-[0.98] disabled:opacity-50 text-xs font-semibold inline-flex items-center gap-1.5 shrink-0"
            >
              <Play className="w-3.5 h-3.5" />
              {running ? "Running..." : "Run Checks"}
            </button>
          )}
        </div>

        {!latestRun ? (
          <div className="py-10 text-center text-xs text-ink-faint neu-inset rounded-xl">
            No check results yet. Click <strong>Run Checks</strong> to verify.
          </div>
        ) : (
          <>
            <div className="kpi-band rounded-2xl overflow-hidden">
              <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 divide-y lg:divide-y-0 md:divide-x divide-edge">
                {[
                  {
                    label: "File Recall",
                    val: `${(latestRun.metrics_json.retrieval_recall_at_k * 100).toFixed(0)}%`,
                  },
                  {
                    label: "Precision",
                    val: `${(latestRun.metrics_json.retrieval_precision_at_k * 100).toFixed(0)}%`,
                  },
                  {
                    label: "Grounded",
                    val: `${(latestRun.metrics_json.citation_grounding_rate * 100).toFixed(0)}%`,
                  },
                  {
                    label: "Zero Fabrication",
                    val: `${(latestRun.metrics_json.zero_fabricated_citation_pass_rate * 100).toFixed(0)}%`,
                  },
                  {
                    label: "SQL Safety",
                    val: `${(latestRun.metrics_json.sql_policy_accuracy * 100).toFixed(0)}%`,
                  },
                  {
                    label: "P95 Latency",
                    val: `${latestRun.metrics_json.p95_latency_ms.toFixed(0)} ms`,
                  },
                ].map((m) => (
                  <div key={m.label} className="p-3.5">
                    <div className="text-[11px] text-ink-muted">{m.label}</div>
                    <div className="mt-1 font-display text-lg font-bold font-mono tabular-nums text-ink">
                      {m.val}
                    </div>
                  </div>
                ))}
              </div>
            </div>

            <div className="overflow-x-auto neu-inset rounded-2xl">
              <table className="min-w-full text-xs border-collapse">
                <thead>
                  <tr className="border-b border-edge bg-subtle/70 text-left text-ink-muted">
                    <th className="py-2.5 px-3 font-medium">Case</th>
                    <th className="py-2.5 px-3 font-medium">Type</th>
                    <th className="py-2.5 px-3 font-medium">Status</th>
                    <th className="py-2.5 px-3 font-medium">Sources</th>
                    <th className="py-2.5 px-3 font-medium">Time</th>
                    <th className="py-2.5 px-3 font-medium">Result</th>
                  </tr>
                </thead>
                <tbody>
                  {latestRun.details_json.map((row) => (
                    <tr key={String(row.id)} className="border-b border-edge/50 last:border-b-0">
                      <td className="py-2 px-3 font-mono font-medium text-ink">
                        {String(row.id)}
                      </td>
                      <td className="py-2 px-3 text-ink-muted">{String(row.category)}</td>
                      <td className="py-2 px-3 font-mono text-ink-muted">
                        {String(row.actual_grounding)}
                      </td>
                      <td className="py-2 px-3 font-mono tabular-nums text-ink">
                        {String(row.citations_count)}
                      </td>
                      <td className="py-2 px-3 font-mono tabular-nums text-ink">
                        {String(row.latency_ms)} ms
                      </td>
                      <td className="py-2 px-3">
                        {row.passed ? (
                          <span className="inline-flex items-center gap-1 text-[var(--chart-positive)] font-medium">
                            <CheckCircle2 className="w-3.5 h-3.5" /> Pass
                          </span>
                        ) : (
                          <span className="inline-flex items-center gap-1 text-[var(--err-ink)] font-medium">
                            <XCircle className="w-3.5 h-3.5" /> Fail
                          </span>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </>
        )}
      </section>
    </div>
  );
}
