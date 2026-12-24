import { lazy, Suspense, useCallback, useEffect, useState } from "react";
import {
  Activity,
  BarChart3,
  Command,
  FileStack,
  LayoutDashboard,
  LogOut,
  Menu,
  MessageSquare,
  RefreshCw,
  Shield,
  X,
} from "lucide-react";
import { api } from "./lib/api";
import { AppRoute, RouterProvider, useRouter } from "./lib/router";
import { ThemeProvider } from "./lib/theme";
import type { HealthStatus, TokenResponse, User } from "./types/api";
import { AuthView } from "./components/AuthView";
import { CommandPalette } from "./components/CommandPalette";
import { ErrorBoundary } from "./components/ErrorBoundary";
import { ThemeSelector } from "./components/ThemeSelector";

const ChatWorkspace = lazy(() =>
  import("./components/ChatWorkspace").then((m) => ({ default: m.ChatWorkspace }))
);
const OverviewView = lazy(() =>
  import("./components/OverviewView").then((m) => ({ default: m.OverviewView }))
);
const DocumentsView = lazy(() =>
  import("./components/DocumentsView").then((m) => ({ default: m.DocumentsView }))
);
const AnalyticsView = lazy(() =>
  import("./components/AnalyticsView").then((m) => ({ default: m.AnalyticsView }))
);
const EvaluationView = lazy(() =>
  import("./components/EvaluationView").then((m) => ({ default: m.EvaluationView }))
);
const AdminGovernanceView = lazy(() =>
  import("./components/AdminGovernanceView").then((m) => ({ default: m.AdminGovernanceView }))
);
const NotFoundView = lazy(() =>
  import("./components/NotFoundView").then((m) => ({ default: m.NotFoundView }))
);

const STORAGE_KEY = "aei_auth_token";

interface NavItem {
  route: AppRoute;
  matchRoutes?: AppRoute[];
  label: string;
  title: string;
  Icon: typeof MessageSquare;
  adminOnly?: boolean;
}

const NAV_ITEMS: NavItem[] = [
  {
    route: "/overview",
    label: "Overview",
    title: "Overview",
    Icon: LayoutDashboard,
  },
  {
    route: "/analytics",
    matchRoutes: ["/analytics", "/analytics/sql-lab", "/analytics/connectors"],
    label: "Dashboard",
    title: "Dashboard",
    Icon: BarChart3,
  },
  {
    route: "/knowledge",
    label: "Documents",
    title: "Documents",
    Icon: FileStack,
  },
  {
    route: "/intelligence",
    label: "Ask AI",
    title: "Intelligence",
    Icon: MessageSquare,
  },
  {
    route: "/quality",
    label: "System",
    title: "System & Quality",
    Icon: Activity,
  },
  {
    route: "/governance",
    label: "Governance",
    title: "Governance",
    Icon: Shield,
    adminOnly: true,
  },
];

function getInitials(name?: string | null): string {
  const clean = (name || "User").trim();
  const parts = clean.split(/\s+/);
  if (parts.length >= 2) return (parts[0][0] + parts[1][0]).toUpperCase();
  return clean.slice(0, 2).toUpperCase();
}

function RouteFallbackSkeleton() {
  return (
    <div className="space-y-4">
      <div className="h-16 rounded-2xl neu-inset animate-pulse" />
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <div className="lg:col-span-8 h-72 rounded-2xl neu-inset animate-pulse" />
        <div className="lg:col-span-4 h-72 rounded-2xl neu-inset animate-pulse" />
      </div>
    </div>
  );
}

function AppShell() {
  const { pathname, route, searchParams, navigate, goBack } = useRouter();
  const [token, setToken] = useState<string | null>(() => localStorage.getItem(STORAGE_KEY));
  const [user, setUser] = useState<User | null>(null);
  const [health, setHealth] = useState<HealthStatus | null>(null);
  const [bootstrapping, setBootstrapping] = useState<boolean>(Boolean(token));
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [paletteOpen, setPaletteOpen] = useState(false);
  const [refreshingHealth, setRefreshingHealth] = useState(false);

  const refreshHealth = useCallback(async () => {
    setRefreshingHealth(true);
    try {
      const h = await api.health();
      setHealth(h);
    } catch {
      // Preserve last known health badge if transient probe fails
    } finally {
      setRefreshingHealth(false);
    }
  }, []);

  useEffect(() => {
    if (!token) {
      setBootstrapping(false);
      return;
    }
    let cancelled = false;
    Promise.all([api.me(token), api.health().catch(() => null)])
      .then(([profile, healthRes]) => {
        if (!cancelled) {
          setUser(profile);
          setHealth(healthRes);
        }
      })
      .catch(() => {
        if (!cancelled) {
          localStorage.removeItem(STORAGE_KEY);
          setToken(null);
          setUser(null);
        }
      })
      .finally(() => {
        if (!cancelled) setBootstrapping(false);
      });
    return () => {
      cancelled = true;
    };
  }, [token]);

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setPaletteOpen((v) => !v);
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, []);

  function handleAuthenticated(auth: TokenResponse) {
    localStorage.setItem(STORAGE_KEY, auth.access_token);
    setToken(auth.access_token);
    setUser(auth.user);
    if (pathname === "/" || pathname === "/login") {
      navigate("/intelligence", { replace: true });
    }
  }

  function handleLogout() {
    localStorage.removeItem(STORAGE_KEY);
    setToken(null);
    setUser(null);
    navigate("/login", { replace: true });
  }

  if (bootstrapping) {
    return (
      <div className="min-h-dvh flex items-center justify-center bg-ambient text-ink-muted text-sm">
        Loading workspace...
      </div>
    );
  }

  if (!token || !user) {
    return <AuthView onAuthenticated={handleAuthenticated} />;
  }

  const visibleNav = NAV_ITEMS.filter((item) => !item.adminOnly || user.role === "admin");
  const activeMeta = visibleNav.find(
    (n) => n.route === route || n.matchRoutes?.includes(route)
  );

  const sessionParam = searchParams.get("session");
  const promptParam = searchParams.get("q");
  const docParam = searchParams.get("doc");

  return (
    <div className="min-h-dvh lg:h-dvh bg-ambient text-ink flex flex-col lg:flex-row lg:overflow-hidden transition-colors duration-200">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:top-2 focus:left-2 focus:z-50 focus:px-3 focus:py-2 focus:rounded-xl focus:bg-brand focus:text-on-brand focus:text-xs"
      >
        Skip to content
      </a>

      {/* Frosted Glass + Tactile Neumorphic Navigation Rail */}
      <aside className="glass-rail text-rail-ink lg:w-60 lg:shrink-0 flex flex-col justify-between border-b lg:border-b-0 lg:border-r border-rail-edge transition-colors duration-200">
        <div className="flex-1 overflow-y-auto">
          <div className="px-5 h-16 flex items-center justify-between">
            <button
              type="button"
              onClick={() => navigate("/overview")}
              className="flex items-center gap-3 text-left group focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand rounded-xl"
            >
              <div className="w-8 h-8 rounded-xl bg-brand neu-btn-primary flex items-center justify-center">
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
              <span className="font-display text-[15px] font-bold tracking-tight text-rail-ink">
                ApexCloud
              </span>
            </button>

            <button
              type="button"
              aria-label="Toggle navigation menu"
              onClick={() => setMobileMenuOpen((v) => !v)}
              className="lg:hidden p-2 rounded-xl neu-btn-ghost text-rail-ink"
            >
              {mobileMenuOpen ? <X className="w-4 h-4" /> : <Menu className="w-4 h-4" />}
            </button>
          </div>

          <nav
            aria-label="Primary navigation"
            className={`px-3.5 py-3 space-y-1.5 ${mobileMenuOpen ? "block" : "hidden lg:block"}`}
          >
            {visibleNav.map(({ route: rPath, matchRoutes, label, Icon }) => {
              const isActive = route === rPath || Boolean(matchRoutes?.includes(route));
              return (
                <button
                  key={rPath}
                  type="button"
                  onClick={() => {
                    navigate(rPath);
                    setMobileMenuOpen(false);
                  }}
                  className={`w-full flex items-center gap-3 px-3.5 py-2.5 rounded-xl text-[13px] transition-all duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand ${
                    isActive
                      ? "neu-inset text-brand font-semibold"
                      : "text-rail-muted hover:text-rail-ink hover:bg-rail-surface/50 font-medium"
                  }`}
                >
                  <Icon
                    className={`w-4 h-4 shrink-0 ${
                      isActive ? "text-brand" : "text-rail-muted"
                    }`}
                  />
                  <span className="truncate">{label}</span>
                </button>
              );
            })}
          </nav>
        </div>

        {/* Sculpted User Profile Tile */}
        <div
          className={`p-3.5 border-t border-rail-edge ${mobileMenuOpen ? "block" : "hidden lg:block"}`}
        >
          <div className="surface-card rounded-2xl p-2.5 flex items-center justify-between gap-2">
            <div className="flex items-center gap-2.5 min-w-0">
              <div className="w-8 h-8 rounded-xl neu-inset flex items-center justify-center text-[11px] font-bold text-brand shrink-0">
                {getInitials(user.full_name)}
              </div>
              <div className="min-w-0">
                <div className="text-xs font-semibold text-ink truncate">{user.full_name}</div>
                <div className="text-[10.5px] text-ink-muted capitalize">{user.role}</div>
              </div>
            </div>

            <button
              type="button"
              onClick={handleLogout}
              title="Sign out"
              aria-label="Sign out"
              className="p-2 rounded-xl neu-btn-ghost text-ink-muted hover:text-[var(--err-ink)]"
            >
              <LogOut className="w-3.5 h-3.5" />
            </button>
          </div>
        </div>
      </aside>

      {/* Main Workspace Canvas */}
      <div className="flex-1 flex flex-col min-w-0 lg:h-dvh">
        <header className="header-bar backdrop-blur border-b px-6 h-16 flex items-center justify-between gap-3 sticky top-0 z-20 shrink-0 transition-colors duration-200">
          <h1 className="font-display text-lg font-bold tracking-tight text-ink truncate">
            {activeMeta?.title ?? "Workspace"}
          </h1>

          <div className="flex items-center gap-2.5 shrink-0">
            <ThemeSelector />

            <button
              type="button"
              onClick={() => setPaletteOpen(true)}
              aria-label="Open quick jump palette"
              className="neu-btn-ghost inline-flex items-center gap-2 px-3 py-1.5 rounded-xl text-xs font-medium text-ink"
            >
              <Command className="w-3.5 h-3.5 text-brand" />
              <span className="hidden sm:inline">Jump</span>
              <kbd className="hidden sm:inline-block text-[10px] font-mono text-ink-faint">
                ⌘K
              </kbd>
            </button>

            {health && (
              <button
                type="button"
                onClick={() => void refreshHealth()}
                title={`Model: ${health.llm_model} (click to refresh)`}
                className="neu-btn-ghost hidden md:inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-[11px] text-ink-muted hover:text-ink"
              >
                <span
                  className={`w-1.5 h-1.5 rounded-full ${
                    health.status === "ok"
                      ? "bg-[var(--chart-positive)]"
                      : "bg-[var(--chart-secondary)]"
                  }`}
                />
                <span className="font-mono max-w-[130px] truncate">{health.llm_model}</span>
                <RefreshCw
                  className={`w-3 h-3 text-ink-faint ${refreshingHealth ? "animate-spin" : ""}`}
                />
              </button>
            )}
          </div>
        </header>

        <main id="main-content" className="flex-1 p-5 lg:p-7 overflow-y-auto">
          <div className="max-w-[1380px] mx-auto space-y-6">
            <Suspense fallback={<RouteFallbackSkeleton />}>
              {route === "/overview" && (
                <OverviewView token={token} user={user} onNavigate={navigate} />
              )}
              {route === "/intelligence" && (
                <ChatWorkspace
                  token={token}
                  initialSessionId={sessionParam}
                  initialPrompt={promptParam}
                  onNavigate={navigate}
                />
              )}
              {route === "/knowledge" && (
                <DocumentsView
                  token={token}
                  userRole={user.role}
                  userId={user.id}
                  initialDocId={docParam}
                />
              )}
              {route === "/analytics" && (
                <AnalyticsView token={token} subView="bi" onNavigate={navigate} />
              )}
              {route === "/analytics/sql-lab" && (
                <AnalyticsView token={token} subView="sql-lab" onNavigate={navigate} />
              )}
              {route === "/analytics/connectors" && (
                <AnalyticsView token={token} subView="connectors" onNavigate={navigate} />
              )}
              {route === "/quality" && <EvaluationView token={token} userRole={user.role} />}
              {route === "/governance" &&
                (user.role === "admin" ? (
                  <AdminGovernanceView token={token} currentUserId={user.id} />
                ) : (
                  <NotFoundView pathname={pathname} onNavigate={navigate} onBack={goBack} />
                ))}
              {route === "/not-found" && (
                <NotFoundView pathname={pathname} onNavigate={navigate} onBack={goBack} />
              )}
            </Suspense>
          </div>
        </main>
      </div>

      <CommandPalette
        open={paletteOpen}
        onClose={() => setPaletteOpen(false)}
        onNavigate={navigate}
        token={token}
        userRole={user.role}
      />
    </div>
  );
}

export function App() {
  return (
    <ErrorBoundary>
      <ThemeProvider>
        <RouterProvider>
          <AppShell />
        </RouterProvider>
      </ThemeProvider>
    </ErrorBoundary>
  );
}

export default App;
