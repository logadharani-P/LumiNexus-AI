import { useCallback, useEffect, useState } from "react";
import { RefreshCw, ScrollText } from "lucide-react";
import { api, apiError } from "../../api/client";
import { Badge, Button, Card, CardTitle, EmptyState, Spinner } from "../../components/ui";

interface AuditEntry {
  id: string;
  action: string;
  entity_type: string;
  entity_id: string | null;
  actor: string | null;
  actor_email: string | null;
  details: Record<string, unknown> | null;
  ip_address: string | null;
  created_at: string | null;
}

export function MunicipalAudit() {
  const [items, setItems] = useState<AuditEntry[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const { data } = await api.get("/municipal/audit-logs");
      setItems(data.items ?? []);
    } catch (err) {
      setError(apiError(err));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="font-display text-3xl font-semibold text-white">Audit log</h1>
          <p className="mt-1 text-slate-400">Every consequential action is recorded with actor and entity.</p>
        </div>
        <Button variant="secondary" onClick={() => void load()}>
          <RefreshCw className="h-4 w-4" /> Refresh
        </Button>
      </div>

      {error ? <p className="text-sm text-rose-300">{error}</p> : null}
      {loading ? (
        <div className="flex min-h-[30vh] items-center justify-center">
          <Spinner className="h-8 w-8 text-brand-400" />
        </div>
      ) : items.length === 0 ? (
        <EmptyState title="No audit entries yet" hint="Actions such as assignment, verification and leave decisions will appear here." />
      ) : (
        <Card className="overflow-x-auto p-0">
          <div className="flex items-center gap-2 border-b border-white/10 px-5 py-4">
            <ScrollText className="h-4 w-4 text-brand-300" />
            <CardTitle>{items.length} recent entries</CardTitle>
          </div>
          <table className="w-full min-w-[800px] text-left text-sm">
            <thead className="bg-night-900/60 text-xs uppercase tracking-wide text-slate-400">
              <tr>
                <th className="px-4 py-3">Time</th>
                <th className="px-4 py-3">Action</th>
                <th className="px-4 py-3">Actor</th>
                <th className="px-4 py-3">Entity</th>
                <th className="px-4 py-3">Details</th>
                <th className="px-4 py-3">IP</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-white/5">
              {items.map((entry) => (
                <tr key={entry.id} className="align-top">
                  <td className="px-4 py-3 text-xs text-slate-400">
                    {entry.created_at ? new Date(entry.created_at).toLocaleString() : "—"}
                  </td>
                  <td className="px-4 py-3 font-mono text-xs text-brand-300">{entry.action}</td>
                  <td className="px-4 py-3 text-slate-300">
                    {entry.actor ?? "system"}
                    {entry.actor_email ? <span className="block text-xs text-slate-500">{entry.actor_email}</span> : null}
                  </td>
                  <td className="px-4 py-3 text-xs text-slate-400">
                    {entry.entity_type}
                    {entry.entity_id ? <span className="block font-mono">{entry.entity_id}</span> : null}
                  </td>
                  <td className="px-4 py-3 text-xs text-slate-400">
                    {entry.details ? <code className="break-all">{JSON.stringify(entry.details)}</code> : "—"}
                  </td>
                  <td className="px-4 py-3 text-xs text-slate-500">{entry.ip_address ?? "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      )}
    </div>
  );
}