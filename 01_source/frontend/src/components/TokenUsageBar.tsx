import { Gauge, Sparkles } from "lucide-react";
import type { TokenUsage } from "../types/api";

interface TokenUsageBarProps {
  usage: TokenUsage;
  sessionTotalTokens?: number;
  compact?: boolean;
}

function sourceLabel(source: string): { label: string; dotClass: string } {
  if (source === "provider_exact") {
    return { label: "Exact API", dotClass: "bg-[var(--chart-positive)]" };
  }
  if (source === "policy_guardrail") {
    return { label: "0 tok (Blocked)", dotClass: "bg-ink-faint" };
  }
  return { label: "Est. Offline", dotClass: "bg-[var(--chart-secondary)]" };
}

export function TokenUsageBar({
  usage,
  sessionTotalTokens,
  compact = false,
}: TokenUsageBarProps) {
  const budget = Math.max(usage.budget_limit || 1800, 1);
  const totalForScale = Math.max(budget, usage.total_tokens, 1);

  const sysPct = Math.min(100, (usage.system_query_tokens / totalForScale) * 100);
  const ctxPct = Math.min(100 - sysPct, (usage.context_tokens_sent / totalForScale) * 100);
  const outPct = Math.min(
    100 - sysPct - ctxPct,
    (usage.completion_tokens / totalForScale) * 100
  );
  const budgetUtilization = Math.round((usage.context_tokens_sent / budget) * 100);

  const badge = sourceLabel(usage.source);
  const utilColor =
    budgetUtilization > 90
      ? "text-[var(--err-ink)]"
      : budgetUtilization > 75
        ? "text-[var(--warn-ink)]"
        : "text-ink-muted";

  return (
    <div
      className={`rounded-xl neu-inset ${compact ? "px-3 py-2 space-y-1.5" : "px-3.5 py-2.5 space-y-2"}`}
      aria-label="Token usage meter"
    >
      <div className="flex flex-wrap items-center justify-between gap-2 text-[11px]">
        <div className="flex flex-wrap items-center gap-2 min-w-0">
          <span className="inline-flex items-center gap-1 font-semibold text-ink">
            <Gauge className="w-3.5 h-3.5 text-brand shrink-0" />
            Tokens
          </span>
          <span className="font-mono font-semibold text-ink tabular-nums">
            {usage.total_tokens.toLocaleString()}
          </span>
          <span className={`font-mono tabular-nums ${utilColor}`}>
            · ctx {usage.context_tokens_sent.toLocaleString()}/{budget.toLocaleString()} ({budgetUtilization}%)
          </span>
          {usage.tokens_saved > 0 && (
            <span className="inline-flex items-center gap-1 px-1.5 py-0.5 rounded-full text-[10px] font-mono font-semibold status-ok border">
              <Sparkles className="w-2.5 h-2.5" />
              -{usage.tokens_saved.toLocaleString()} tok ({usage.savings_pct}%)
            </span>
          )}
        </div>

        <div className="flex items-center gap-2.5 text-[10.5px] font-mono text-ink-muted">
          <span className="inline-flex items-center gap-1" title={`Tokenizer: ${usage.tokenizer}`}>
            <span className={`w-1.5 h-1.5 rounded-full ${badge.dotClass}`} />
            {badge.label}
          </span>
          {typeof sessionTotalTokens === "number" && sessionTotalTokens > 0 && (
            <span className="tabular-nums text-ink-faint">
              Session {sessionTotalTokens.toLocaleString()}
            </span>
          )}
        </div>
      </div>

      {/* Stacked Segmented Token Bar */}
      <div
        className="h-2 w-full rounded-full bg-recessed overflow-hidden flex"
        role="progressbar"
        aria-valuenow={usage.context_tokens_sent}
        aria-valuemin={0}
        aria-valuemax={budget}
        aria-label="Context token budget utilization"
      >
        <div
          className="h-full bg-slate-400/70 transition-all duration-300"
          style={{ width: `${sysPct}%` }}
          title={`Prompt & query: ${usage.system_query_tokens} tok`}
        />
        <div
          className="h-full bg-[var(--chart-primary)] transition-all duration-300"
          style={{ width: `${ctxPct}%` }}
          title={`Compressed RAG/SQL context: ${usage.context_tokens_sent} tok (raw: ${usage.context_tokens_raw} tok)`}
        />
        <div
          className="h-full bg-[var(--chart-positive)] transition-all duration-300"
          style={{ width: `${outPct}%` }}
          title={`Answer output: ${usage.completion_tokens} tok`}
        />
      </div>

      {!compact && (
        <div className="flex flex-wrap items-center justify-between gap-2 text-[10.5px] text-ink-faint font-mono">
          <div className="flex flex-wrap items-center gap-3">
            <span className="inline-flex items-center gap-1">
              <span className="w-2 h-2 rounded-sm bg-slate-400/70" />
              Prompt {usage.system_query_tokens}
            </span>
            <span className="inline-flex items-center gap-1">
              <span className="w-2 h-2 rounded-sm bg-[var(--chart-primary)]" />
              Context {usage.context_tokens_sent}
              {usage.context_tokens_raw > usage.context_tokens_sent && (
                <span className="line-through opacity-70">{usage.context_tokens_raw}</span>
              )}
            </span>
            <span className="inline-flex items-center gap-1">
              <span className="w-2 h-2 rounded-sm bg-[var(--chart-positive)]" />
              Output {usage.completion_tokens}
            </span>
          </div>
          {usage.chunks_raw > 0 && (
            <span className="tabular-nums">
              {usage.chunks_kept}/{usage.chunks_raw} source(s) sent
            </span>
          )}
        </div>
      )}
    </div>
  );
}
