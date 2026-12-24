import { FormEvent, useState } from "react";
import { Check, ArrowRight } from "lucide-react";
import { api, ApiError } from "../lib/api";
import type { TokenResponse } from "../types/api";
import { ThemeSelector } from "./ThemeSelector";

interface AuthViewProps {
  onAuthenticated: (auth: TokenResponse) => void;
}

const SANDBOX_PROFILES = [
  {
    label: "Elena Vance",
    title: "Administrator",
    role: "admin",
    email: "admin@aei-demo.org",
    pass: "AdminDemo!2026",
    note: "Full governance, user access, uploads & analytics",
  },
  {
    label: "Arjun Rao",
    title: "Lead Analyst",
    role: "analyst",
    email: "analyst@aei-demo.org",
    pass: "AnalystDemo!2026",
    note: "Upload documents, explore SQL & ask AI",
  },
  {
    label: "Maya Patel",
    title: "Viewer",
    role: "viewer",
    email: "viewer@aei-demo.org",
    pass: "ViewerDemo!2026",
    note: "Browse dashboards, ask questions & export PDF/CSV",
  },
];

const HIGHLIGHTS = [
  "Upload Excel, CSV, PDF, and Word documents for unified analysis",
  "Track revenue trends, regional KPIs, and interactive drilldowns",
  "Every AI answer includes clickable citations and read-only SQL checks",
];

export function AuthView({ onAuthenticated }: AuthViewProps) {
  const [mode, setMode] = useState<"login" | "register">("login");
  const [email, setEmail] = useState("analyst@aei-demo.org");
  const [fullName, setFullName] = useState("");
  const [password, setPassword] = useState("AnalystDemo!2026");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setNotice(null);
    setLoading(true);
    try {
      if (mode === "register") {
        await api.register(email, fullName, password);
        setNotice("Account created with Viewer permissions. Signing in...");
      }
      const tokenResp = await api.login(email, password);
      onAuthenticated(tokenResp);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Authentication failed. Please retry.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="min-h-dvh bg-ambient text-ink flex flex-col lg:flex-row transition-colors duration-200">
      {/* Left Frosted Glass + Tactile Neumorphic Overview */}
      <section className="lg:w-7/12 p-8 lg:p-16 flex flex-col justify-between glass-rail text-rail-ink border-b lg:border-b-0 lg:border-r border-rail-edge">
        <div className="max-w-xl">
          <div className="flex items-center gap-3">
            <div className="w-9 h-9 rounded-xl bg-brand neu-btn-primary flex items-center justify-center">
              <svg
                className="w-4 h-4 text-on-brand"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth="2.1"
              >
                <path d="M12 2L2 7l10 5 10-5-10-5z" />
                <path d="M2 17l10 5 10-5" />
                <path d="M2 12l10 5 10-5" />
              </svg>
            </div>
            <div className="font-display text-sm font-bold tracking-tight text-rail-ink">
              ApexCloud Intelligence
            </div>
          </div>

          <h1 className="mt-12 font-display text-3xl lg:text-5xl font-bold tracking-tight text-rail-ink leading-[1.12]">
            Clear answers from your documents and business data.
          </h1>

          <p className="mt-4 text-rail-muted text-base leading-relaxed">
            Ask questions across company files and live metrics without guesswork. Every figure and
            statement links directly to its verified source.
          </p>

          <ul className="mt-10 space-y-4 text-sm text-rail-ink">
            {HIGHLIGHTS.map((item) => (
              <li key={item} className="flex items-start gap-3">
                <span className="w-6 h-6 rounded-full neu-inset flex items-center justify-center shrink-0 mt-0.5">
                  <Check className="w-3.5 h-3.5 text-brand" />
                </span>
                <span>{item}</span>
              </li>
            ))}
          </ul>
        </div>

        <footer className="mt-12 pt-5 border-t border-rail-edge flex items-center justify-between text-xs text-rail-muted">
          <span>Enterprise Knowledge &amp; Analytics Workspace</span>
        </footer>
      </section>

      {/* Right Tactile Sign-In Form */}
      <section className="lg:w-5/12 p-8 lg:p-14 flex items-center justify-center bg-canvas text-ink">
        <div className="w-full max-w-md space-y-4">
          <div className="flex justify-end">
            <ThemeSelector compact />
          </div>

          <div className="surface-card rounded-2xl p-7">
            <div className="mb-5">
              <h2 className="font-display text-xl font-bold tracking-tight text-ink">
                {mode === "login" ? "Sign in" : "Create account"}
              </h2>
              <p className="text-xs text-ink-muted mt-1">
                {mode === "login"
                  ? "Continue with your workspace account or a sample profile below."
                  : "New accounts start with Viewer permissions."}
              </p>
            </div>

            <div className="neu-inset flex rounded-xl p-1 mb-5" role="tablist">
              <button
                type="button"
                role="tab"
                aria-selected={mode === "login"}
                onClick={() => {
                  setMode("login");
                  setError(null);
                }}
                className={`flex-1 py-1.5 text-xs font-medium rounded-lg transition-all duration-150 ${
                  mode === "login"
                    ? "neu-pill text-ink font-semibold"
                    : "text-ink-muted hover:text-ink"
                }`}
              >
                Sign In
              </button>
              <button
                type="button"
                role="tab"
                aria-selected={mode === "register"}
                onClick={() => {
                  setMode("register");
                  setEmail("");
                  setPassword("");
                  setError(null);
                }}
                className={`flex-1 py-1.5 text-xs font-medium rounded-lg transition-all duration-150 ${
                  mode === "register"
                    ? "neu-pill text-ink font-semibold"
                    : "text-ink-muted hover:text-ink"
                }`}
              >
                Register
              </button>
            </div>

            {error && (
              <div role="alert" className="mb-4 p-3 rounded-xl border status-err text-xs font-medium">
                {error}
              </div>
            )}
            {notice && (
              <div className="mb-4 p-3 rounded-xl border status-ok text-xs font-medium">
                {notice}
              </div>
            )}

            <form onSubmit={handleSubmit} className="space-y-4">
              {mode === "register" && (
                <div>
                  <label htmlFor="full-name" className="block text-xs font-medium text-ink">
                    Full name
                  </label>
                  <input
                    id="full-name"
                    type="text"
                    required
                    minLength={2}
                    value={fullName}
                    onChange={(e) => setFullName(e.target.value)}
                    placeholder="Alex Morgan"
                    className="neu-inset mt-1.5 w-full px-3.5 py-2.5 text-sm rounded-xl text-ink focus:outline-none focus:ring-2 focus:ring-brand/40"
                  />
                </div>
              )}

              <div>
                <label htmlFor="email" className="block text-xs font-medium text-ink">
                  Email
                </label>
                <input
                  id="email"
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  className="neu-inset mt-1.5 w-full px-3.5 py-2.5 text-sm rounded-xl text-ink focus:outline-none focus:ring-2 focus:ring-brand/40"
                />
              </div>

              <div>
                <label htmlFor="password" className="block text-xs font-medium text-ink">
                  Password
                </label>
                <input
                  id="password"
                  type="password"
                  required
                  minLength={8}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  className="neu-inset mt-1.5 w-full px-3.5 py-2.5 text-sm rounded-xl text-ink focus:outline-none focus:ring-2 focus:ring-brand/40"
                />
              </div>

              <button
                type="submit"
                disabled={loading}
                className="neu-btn-primary w-full py-2.5 px-4 rounded-xl bg-brand hover:bg-brand-hover disabled:opacity-60 text-on-brand font-semibold text-sm inline-flex items-center justify-center gap-2"
              >
                <span>
                  {loading
                    ? "Signing in..."
                    : mode === "login"
                    ? "Sign in to platform"
                    : "Create account & sign in"}
                </span>
                <ArrowRight className="w-4 h-4" />
              </button>
            </form>

            <div className="mt-5 pt-4 border-t border-edge">
              <div className="text-[11px] font-medium text-ink-faint mb-2.5">Quick profiles</div>
              <div className="space-y-2">
                {SANDBOX_PROFILES.map((acct) => (
                  <button
                    key={acct.role}
                    type="button"
                    onClick={() => {
                      setMode("login");
                      setEmail(acct.email);
                      setPassword(acct.pass);
                      setError(null);
                    }}
                    className={`w-full text-left px-3 py-2.5 rounded-xl transition-all flex items-center justify-between gap-2 ${
                      email === acct.email && mode === "login"
                        ? "neu-inset text-ink"
                        : "neu-btn-ghost opacity-90 hover:opacity-100"
                    }`}
                  >
                    <div className="min-w-0">
                      <div className="text-xs font-semibold text-ink">
                        {acct.label} <span className="font-normal text-ink-muted">· {acct.title}</span>
                      </div>
                      <div className="text-[11px] text-ink-faint truncate">{acct.note}</div>
                    </div>
                  </button>
                ))}
              </div>
            </div>
          </div>
        </div>
      </section>
    </div>
  );
}
