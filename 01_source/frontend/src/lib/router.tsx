import {
  createContext,
  ReactNode,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
} from "react";

export type AppRoute =
  | "/overview"
  | "/intelligence"
  | "/analytics"
  | "/analytics/sql-lab"
  | "/analytics/connectors"
  | "/knowledge"
  | "/quality"
  | "/governance"
  | "/not-found";

const VALID_PATHS = new Set<string>([
  "/",
  "/login",
  "/overview",
  "/dashboard",
  "/intelligence",
  "/analytics",
  "/analytics/sql-lab",
  "/analytics/connectors",
  "/knowledge",
  "/quality",
  "/governance",
]);

interface RouterLocation {
  pathname: string;
  search: string;
}

interface RouterContextValue {
  pathname: string;
  route: AppRoute;
  searchParams: URLSearchParams;
  navigate: (to: string, opts?: { replace?: boolean }) => void;
  goBack: () => void;
}

const RouterContext = createContext<RouterContextValue | null>(null);

function normalizeRoute(pathname: string): AppRoute {
  const clean = pathname.length > 1 ? pathname.replace(/\/+$/, "") : pathname;
  if (clean === "/" || clean === "/login") return "/intelligence";
  if (clean === "/dashboard") return "/analytics";
  if (VALID_PATHS.has(clean)) return clean as AppRoute;
  return "/not-found";
}

function readWindowLocation(): RouterLocation {
  if (typeof window === "undefined") {
    return { pathname: "/intelligence", search: "" };
  }
  return {
    pathname: window.location.pathname || "/",
    search: window.location.search || "",
  };
}

export function RouterProvider({ children }: { children: ReactNode }) {
  const [loc, setLoc] = useState<RouterLocation>(readWindowLocation);

  useEffect(() => {
    const onPop = () => setLoc(readWindowLocation());
    window.addEventListener("popstate", onPop);
    return () => window.removeEventListener("popstate", onPop);
  }, []);

  const navigate = useCallback((to: string, opts?: { replace?: boolean }) => {
    if (typeof window === "undefined") return;
    const url = new URL(to, window.location.origin);
    const nextPath = url.pathname || "/";
    const nextSearch = url.search || "";
    const full = `${nextPath}${nextSearch}`;
    if (opts?.replace) {
      window.history.replaceState({}, "", full);
    } else {
      window.history.pushState({}, "", full);
    }
    setLoc({ pathname: nextPath, search: nextSearch });
  }, []);

  const goBack = useCallback(() => {
    if (typeof window !== "undefined" && window.history.length > 1) {
      window.history.back();
    } else {
      navigate("/intelligence");
    }
  }, [navigate]);

  const value = useMemo<RouterContextValue>(
    () => ({
      pathname: loc.pathname,
      route: normalizeRoute(loc.pathname),
      searchParams: new URLSearchParams(loc.search),
      navigate,
      goBack,
    }),
    [loc.pathname, loc.search, navigate, goBack]
  );

  return <RouterContext.Provider value={value}>{children}</RouterContext.Provider>;
}

export function useRouter(): RouterContextValue {
  const ctx = useContext(RouterContext);
  if (!ctx) {
    throw new Error("useRouter must be used inside RouterProvider");
  }
  return ctx;
}
