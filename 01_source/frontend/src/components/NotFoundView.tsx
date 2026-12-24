import { ArrowLeft, Compass, Home } from "lucide-react";

interface NotFoundViewProps {
  pathname: string;
  onNavigate: (to: string) => void;
  onBack: () => void;
}

export function NotFoundView({ pathname, onNavigate, onBack }: NotFoundViewProps) {
  return (
    <div className="min-h-[60vh] flex items-center justify-center p-6">
      <div className="surface-card rounded-2xl max-w-md w-full p-7 text-center space-y-4">
        <div className="w-12 h-12 rounded-2xl neu-inset flex items-center justify-center mx-auto">
          <Compass className="w-6 h-6 text-brand" />
        </div>
        <div className="space-y-1.5">
          <div className="text-[11px] font-mono uppercase tracking-wider text-ink-faint">
            HTTP 404 · Route Not Found
          </div>
          <h2 className="font-display text-lg font-bold text-ink">Workspace page unavailable</h2>
          <p className="text-xs text-ink-muted leading-relaxed">
            No module matches{" "}
            <code className="px-1.5 py-0.5 rounded-md neu-inset font-mono">{pathname}</code>.
            Return to a verified platform workspace below.
          </p>
        </div>
        <div className="flex flex-wrap items-center justify-center gap-2.5 pt-1">
          <button
            type="button"
            onClick={onBack}
            className="px-3.5 py-2 rounded-xl neu-btn-ghost text-xs font-semibold text-ink inline-flex items-center gap-1.5"
          >
            <ArrowLeft className="w-3.5 h-3.5" />
            Go Back
          </button>
          <button
            type="button"
            onClick={() => onNavigate("/overview")}
            className="px-4 py-2 rounded-xl neu-btn-primary text-xs font-semibold inline-flex items-center gap-1.5"
          >
            <Home className="w-3.5 h-3.5" />
            Executive Overview
          </button>
        </div>
      </div>
    </div>
  );
}
