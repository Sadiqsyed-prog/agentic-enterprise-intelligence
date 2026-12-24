import { useCallback, useEffect, useState } from "react";
import { ShieldCheck, Users, RefreshCw } from "lucide-react";
import { api, ApiError } from "../lib/api";
import type { AuditLogItem, RoleType, User } from "../types/api";

interface AdminGovernanceViewProps {
  token: string;
  currentUserId: string;
}

const ACTION_FILTERS = [
  "",
  "auth.login",
  "auth.login_failed",
  "document.upload",
  "document.delete",
  "sql.executed",
  "sql.refused",
  "report.export",
  "eval.run",
];

export function AdminGovernanceView({ token, currentUserId }: AdminGovernanceViewProps) {
  const [logs, setLogs] = useState<AuditLogItem[]>([]);
  const [users, setUsers] = useState<User[]>([]);
  const [actionFilter, setActionFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const refresh = useCallback(
    async (filter = actionFilter) => {
      setLoading(true);
      setError(null);
      try {
        const [auditData, userData] = await Promise.all([
          api.listAuditLogs(token, filter || undefined),
          api.listUsers(token),
        ]);
        setLogs(Array.isArray(auditData) ? auditData : []);
        setUsers(Array.isArray(userData) ? userData : []);
      } catch (err) {
        setError(err instanceof ApiError ? err.message : "Failed to load governance data.");
      } finally {
        setLoading(false);
      }
    },
    [token, actionFilter]
  );

  useEffect(() => {
    void refresh(actionFilter);
  }, [refresh, actionFilter]);

  async function handleRoleChange(userId: string, role: RoleType) {
    setError(null);
    try {
      await api.updateUserRole(token, userId, role);
      await refresh();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to update user role.");
    }
  }

  return (
    <div className="space-y-5 stagger-in">
      {error && (
        <div role="alert" className="p-3.5 rounded-lg border status-err text-xs font-medium">
          {error}
        </div>
      )}

      {/* User & RBAC Management */}
      <div className="surface-card rounded-2xl p-5 space-y-3.5">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Users className="w-5 h-5 text-brand" />
            <h2 className="font-display text-sm font-bold text-ink">
              User &amp; Access Role Governance
            </h2>
          </div>
          <button
            type="button"
            onClick={() => void refresh()}
            className="text-xs px-3 py-1.5 rounded-xl neu-btn-ghost text-ink inline-flex items-center gap-1.5"
          >
            <RefreshCw className="w-3.5 h-3.5" />
            Refresh
          </button>
        </div>

        <div className="overflow-x-auto neu-inset rounded-2xl">
          <table className="min-w-full text-xs border-collapse">
            <thead>
              <tr className="border-b border-edge bg-subtle text-left text-ink-muted">
                <th className="py-2.5 px-3 font-semibold">Email</th>
                <th className="py-2.5 px-3 font-semibold">Display Name</th>
                <th className="py-2.5 px-3 font-semibold">Role</th>
                <th className="py-2.5 px-3 font-semibold">Status</th>
              </tr>
            </thead>
            <tbody>
              {users.map((u) => (
                <tr key={u.id} className="border-b border-edge/60 last:border-b-0">
                  <td className="py-2.5 px-3 font-mono text-ink">{u.email}</td>
                  <td className="py-2.5 px-3 font-medium text-ink-muted">{u.full_name}</td>
                  <td className="py-2.5 px-3">
                    <select
                      aria-label={`Role for ${u.email}`}
                      value={u.role}
                      disabled={u.id === currentUserId}
                      onChange={(e) => void handleRoleChange(u.id, e.target.value as RoleType)}
                      className="px-2.5 py-1 rounded-xl neu-inset text-ink text-xs font-mono disabled:opacity-60 focus:outline-none"
                    >
                      <option value="viewer">viewer</option>
                      <option value="analyst">analyst</option>
                      <option value="admin">admin</option>
                    </select>
                  </td>
                  <td className="py-2.5 px-3 font-mono text-ink-muted">
                    {u.is_active ? "active" : "inactive"}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Audit Trail */}
      <div className="surface-card rounded-2xl p-5 space-y-3.5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <ShieldCheck className="w-5 h-5 text-[var(--chart-positive)]" />
            <h2 className="font-display text-sm font-bold text-ink">
              Security &amp; Action Audit Ledger
            </h2>
          </div>

          <select
            aria-label="Filter audit logs by action"
            value={actionFilter}
            onChange={(e) => setActionFilter(e.target.value)}
            className="px-3 py-1.5 rounded-xl neu-inset text-xs font-mono text-ink focus:outline-none"
          >
            {ACTION_FILTERS.map((act) => (
              <option key={act || "all"} value={act}>
                {act || "All Actions"}
              </option>
            ))}
          </select>
        </div>

        {loading ? (
          <div className="h-32 neu-inset rounded-2xl animate-pulse" />
        ) : (
          <div className="overflow-x-auto max-h-[440px] overflow-y-auto neu-inset rounded-2xl">
            <table className="min-w-full text-xs border-collapse">
              <thead>
                <tr className="border-b border-edge bg-subtle text-left text-ink-muted sticky top-0">
                  <th className="py-2.5 px-3 font-semibold">Time</th>
                  <th className="py-2.5 px-3 font-semibold">User</th>
                  <th className="py-2.5 px-3 font-semibold">Action</th>
                  <th className="py-2.5 px-3 font-semibold">Status</th>
                  <th className="py-2.5 px-3 font-semibold">Metadata</th>
                </tr>
              </thead>
              <tbody>
                {logs.map((log) => (
                  <tr key={log.id} className="border-b border-edge/60 last:border-b-0">
                    <td className="py-2 px-3 font-mono text-[11px] text-ink-faint whitespace-nowrap">
                      {new Date(log.created_at).toLocaleString()}
                    </td>
                    <td className="py-2 px-3 font-mono text-ink">
                      {log.user_email || "anonymous"}
                    </td>
                    <td className="py-2 px-3 font-mono font-semibold text-ink">{log.action}</td>
                    <td className="py-2 px-3">
                      <span
                        className={`px-2 py-0.5 rounded-full text-[11px] font-semibold border ${
                          log.status === "success" ? "status-ok" : "status-err"
                        }`}
                      >
                        {log.status}
                      </span>
                    </td>
                    <td className="py-2 px-3 font-mono text-[11px] text-ink-muted max-w-md truncate">
                      {JSON.stringify(log.details)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
