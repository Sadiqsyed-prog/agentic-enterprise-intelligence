import { useEffect, useMemo, useState } from "react";
import {
  Activity,
  BarChart3,
  Cable,
  Database,
  FileStack,
  LayoutDashboard,
  MessageSquare,
  Search,
  Shield,
  X,
} from "lucide-react";
import type { ChatSessionSummary, DocumentItem, RoleType } from "../types/api";
import { api } from "../lib/api";

interface CommandPaletteProps {
  open: boolean;
  onClose: () => void;
  onNavigate: (to: string) => void;
  token: string;
  userRole: RoleType;
}

interface PaletteItem {
  id: string;
  group: "Pages" | "Threads" | "Documents";
  label: string;
  subtitle: string;
  to: string;
  Icon: typeof MessageSquare;
}

export function CommandPalette({
  open,
  onClose,
  onNavigate,
  token,
  userRole,
}: CommandPaletteProps) {
  const [query, setQuery] = useState("");
  const [sessions, setSessions] = useState<ChatSessionSummary[]>([]);
  const [docs, setDocs] = useState<DocumentItem[]>([]);

  useEffect(() => {
    if (!open) return;
    setQuery("");
    let cancelled = false;
    Promise.all([
      api.listSessions(token).catch(() => []),
      api.listDocuments(token).catch(() => []),
    ]).then(([s, d]) => {
      if (!cancelled) {
        setSessions(Array.isArray(s) ? s.slice(0, 6) : []);
        setDocs(Array.isArray(d) ? d.slice(0, 8) : []);
      }
    });
    return () => {
      cancelled = true;
    };
  }, [open, token]);

  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onClose]);

  const items = useMemo<PaletteItem[]>(() => {
    const pages: PaletteItem[] = [
      {
        id: "p-overview",
        group: "Pages",
        label: "Overview",
        subtitle: "Key business metrics, trajectory & quick ask",
        to: "/overview",
        Icon: LayoutDashboard,
      },
      {
        id: "p-intelligence",
        group: "Pages",
        label: "Ask AI",
        subtitle: "Ask questions with source citations and data charts",
        to: "/intelligence",
        Icon: MessageSquare,
      },
      {
        id: "p-analytics",
        group: "Pages",
        label: "Dashboard",
        subtitle: "KPIs, revenue trends, regional mix & recent orders",
        to: "/analytics",
        Icon: BarChart3,
      },
      {
        id: "p-sql",
        group: "Pages",
        label: "SQL Explorer",
        subtitle: "Inspect connected tables & run read-only queries",
        to: "/analytics/sql-lab",
        Icon: Database,
      },
      {
        id: "p-connectors",
        group: "Pages",
        label: "Data Sources",
        subtitle: "Database connection & team workflow fit",
        to: "/analytics/connectors",
        Icon: Cable,
      },
      {
        id: "p-knowledge",
        group: "Pages",
        label: "Documents",
        subtitle: "Upload spreadsheets & files and inspect sources",
        to: "/knowledge",
        Icon: FileStack,
      },
      {
        id: "p-quality",
        group: "Pages",
        label: "System & Quality",
        subtitle: "Model settings, local Ollama & quality checks",
        to: "/quality",
        Icon: Activity,
      },
    ];
    if (userRole === "admin") {
      pages.push({
        id: "p-gov",
        group: "Pages",
        label: "Governance & Audit Ledger",
        subtitle: "RBAC role management & immutable action logs",
        to: "/governance",
        Icon: Shield,
      });
    }

    const threadItems: PaletteItem[] = sessions.map((s) => ({
      id: `s-${s.id}`,
      group: "Threads",
      label: s.title,
      subtitle: "Open saved thread in split workbench",
      to: `/intelligence?session=${encodeURIComponent(s.id)}`,
      Icon: MessageSquare,
    }));

    const docItems: PaletteItem[] = docs.map((d) => ({
      id: `d-${d.id}`,
      group: "Documents",
      label: d.filename,
      subtitle: `${d.chunk_count} indexed chunks · ${d.page_count} page/sheet(s)`,
      to: `/knowledge?doc=${encodeURIComponent(d.id)}`,
      Icon: FileStack,
    }));

    const q = query.trim().toLowerCase();
    const combined = [...pages, ...threadItems, ...docItems];
    if (!q) return combined;
    return combined.filter(
      (i) => i.label.toLowerCase().includes(q) || i.subtitle.toLowerCase().includes(q)
    );
  }, [query, sessions, docs, userRole]);

  if (!open) return null;

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label="Quick navigation command palette"
      className="fixed inset-0 z-50 bg-slate-900/35 backdrop-blur-sm flex items-start justify-center pt-[12vh] px-4"
      onClick={onClose}
    >
      <div
        className="w-full max-w-xl rounded-2xl glass-popover overflow-hidden"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-center gap-2.5 px-4 py-3.5 border-b border-edge">
          <Search className="w-4 h-4 text-brand shrink-0" />
          <input
            type="text"
            autoFocus
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Jump to workspace page, SQL studio, thread, or document..."
            aria-label="Search commands and pages"
            className="flex-1 text-sm bg-transparent text-ink placeholder:text-ink-faint focus:outline-none"
          />
          <button
            type="button"
            onClick={onClose}
            aria-label="Close quick jump"
            className="p-1.5 rounded-xl text-ink-faint hover:text-ink neu-btn-ghost"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        <div className="max-h-80 overflow-y-auto p-2.5 space-y-1">
          {items.length === 0 ? (
            <div className="py-8 text-center text-xs text-ink-faint">
              No matching pages, threads, or documents.
            </div>
          ) : (
            items.map((item) => {
              const Icon = item.Icon;
              return (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => {
                    onNavigate(item.to);
                    onClose();
                  }}
                  className="w-full flex items-center justify-between gap-3 px-3 py-2.5 rounded-xl text-left hover:bg-subtle transition-all group"
                >
                  <div className="flex items-center gap-3 min-w-0">
                    <span className="w-8 h-8 rounded-xl neu-inset text-ink-muted group-hover:text-brand flex items-center justify-center shrink-0 transition-colors">
                      <Icon className="w-4 h-4" />
                    </span>
                    <div className="min-w-0">
                      <div className="text-xs font-semibold text-ink truncate">{item.label}</div>
                      <div className="text-[11px] text-ink-faint truncate">{item.subtitle}</div>
                    </div>
                  </div>
                  <span className="text-[10px] font-mono uppercase px-2 py-0.5 rounded-lg neu-inset text-ink-muted shrink-0">
                    {item.group}
                  </span>
                </button>
              );
            })
          )}
        </div>
      </div>
    </div>
  );
}
