import { useCallback, useEffect, useState, type FormEvent } from "react";
import { ConfirmDialog } from "../components/ConfirmDialog";
import {
  Badge,
  ErrorAlert,
  LoadingCard
} from "../components/StatusStates";
import { platformApi } from "../services/platformApi";
import type { AuditLogOut, RoleName, UserOut } from "../types/api";

export function AdminPage() {
  const [users, setUsers] = useState<UserOut[]>([]);
  const [logs, setLogs] = useState<AuditLogOut[]>([]);
  const [email, setEmail] = useState("");
  const [fullName, setFullName] = useState("");
  const [password, setPassword] = useState("");
  const [role, setRole] = useState<RoleName>("researcher");
  const [toggleTarget, setToggleTarget] = useState<UserOut | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [uResp, lResp] = await Promise.all([
        platformApi.listUsers(),
        platformApi.listAuditLogs()
      ]);
      setUsers(uResp.items);
      setLogs(lResp.items);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to load admin console."
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const handleCreateUser = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      await platformApi.createUser({
        email,
        full_name: fullName,
        password,
        roles: [role]
      });
      setEmail("");
      setFullName("");
      setPassword("");
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "User creation failed.");
    }
  };

  const confirmToggleActive = async () => {
    if (!toggleTarget) return;
    try {
      await platformApi.updateUser(toggleTarget.id, {
        is_active: !toggleTarget.is_active
      });
      setToggleTarget(null);
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "User update failed.");
    }
  };

  if (loading) return <LoadingCard label="Loading administration console..." />;
  if (error) return <ErrorAlert message={error} onRetry={() => void load()} />;

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-lg font-semibold">Administration</h2>
        <p className="text-xs text-slate-600 dark:text-slate-400">
          Manage user accounts, RBAC role assignments, and security audit logs.
        </p>
      </div>

      <form
        onSubmit={handleCreateUser}
        className="grid gap-3 sm:grid-cols-5 rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900"
      >
        <input
          type="email"
          required
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          placeholder="Email"
          className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-800"
        />
        <input
          type="text"
          required
          value={fullName}
          onChange={(e) => setFullName(e.target.value)}
          placeholder="Full name"
          className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-800"
        />
        <input
          type="password"
          required
          minLength={8}
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          placeholder="Password (8+ chars)"
          className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-800"
        />
        <select
          value={role}
          onChange={(e) => setRole(e.target.value as RoleName)}
          aria-label="New user role"
          className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-800"
        >
          <option value="researcher">researcher</option>
          <option value="analyst">analyst</option>
          <option value="viewer">viewer</option>
          <option value="admin">admin</option>
        </select>
        <button
          type="submit"
          className="rounded-lg bg-sky-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-sky-700 cursor-pointer"
        >
          Create User
        </button>
      </form>

      <section className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm dark:border-slate-800 dark:bg-slate-900 overflow-x-auto">
        <h3 className="text-sm font-semibold mb-3">Users ({users.length})</h3>
        <table className="w-full text-left text-xs">
          <thead>
            <tr className="border-b border-slate-200 text-slate-500 dark:border-slate-800">
              <th className="py-2 pr-3">Email</th>
              <th className="py-2 pr-3">Name</th>
              <th className="py-2 pr-3">Roles</th>
              <th className="py-2 pr-3">Status</th>
              <th className="py-2">Action</th>
            </tr>
          </thead>
          <tbody>
            {users.map((u) => (
              <tr
                key={u.id}
                className="border-b border-slate-100 dark:border-slate-800/60"
              >
                <td className="py-2 pr-3 font-medium">{u.email}</td>
                <td className="py-2 pr-3">{u.full_name}</td>
                <td className="py-2 pr-3">
                  <Badge tone="sky">{u.roles.join(", ")}</Badge>
                </td>
                <td className="py-2 pr-3">
                  <Badge tone={u.is_active ? "emerald" : "rose"}>
                    {u.is_active ? "Active" : "Inactive"}
                  </Badge>
                </td>
                <td className="py-2">
                  <button
                    type="button"
                    onClick={() => setToggleTarget(u)}
                    className="text-sky-600 hover:underline cursor-pointer"
                  >
                    {u.is_active ? "Deactivate" : "Reactivate"}
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>

      <section className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm dark:border-slate-800 dark:bg-slate-900 overflow-x-auto">
        <h3 className="text-sm font-semibold mb-3">
          Recent Audit Logs ({logs.length})
        </h3>
        <table className="w-full text-left text-xs">
          <thead>
            <tr className="border-b border-slate-200 text-slate-500 dark:border-slate-800">
              <th className="py-2 pr-3">Action</th>
              <th className="py-2 pr-3">Resource</th>
              <th className="py-2 pr-3">IP</th>
              <th className="py-2">Timestamp</th>
            </tr>
          </thead>
          <tbody>
            {logs.map((log) => (
              <tr
                key={log.id}
                className="border-b border-slate-100 dark:border-slate-800/60"
              >
                <td className="py-2 pr-3 font-mono text-[11px]">
                  {log.action}
                </td>
                <td className="py-2 pr-3">
                  {log.resource_type} {log.resource_id ?? ""}
                </td>
                <td className="py-2 pr-3">{log.ip_address ?? "N/A"}</td>
                <td className="py-2 text-slate-500">{log.created_at}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>

      <ConfirmDialog
        open={toggleTarget !== null}
        title={
          toggleTarget?.is_active ? "Deactivate User?" : "Reactivate User?"
        }
        message={`Change active status for ${toggleTarget?.email ?? ""}?`}
        confirmLabel={toggleTarget?.is_active ? "Deactivate" : "Reactivate"}
        onConfirm={() => void confirmToggleActive()}
        onCancel={() => setToggleTarget(null)}
      />
    </div>
  );
}
