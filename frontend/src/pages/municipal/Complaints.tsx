import { useCallback, useEffect, useState } from "react";
import { Search, RefreshCw } from "lucide-react";
import { api, apiError } from "../../api/client";
import { Badge, Button, Card, CardTitle, EmptyState, Spinner } from "../../components/ui";
import type { Complaint } from "../../types";

const STATUSES = [
  "new",
  "triaged",
  "assigned",
  "in_progress",
  "pending_unassigned",
  "pending_verification",
  "verified",
  "closed",
  "duplicate",
];

function tone(status: string) {
  if (status === "verified" || status === "closed") return "green";
  if (status === "duplicate") return "slate";
  if (status === "pending_verification") return "violet";
  return "amber";
}

export function MunicipalComplaints() {
  const [items, setItems] = useState<Complaint[]>([]);
  const [selected, setSelected] = useState<Complaint | null>(null);
  const [status, setStatus] = useState("");
  const [q, setQ] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [newStatus, setNewStatus] = useState("triaged");
  const [notes, setNotes] = useState("");
  const [saving, setSaving] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const params = new URLSearchParams();
      if (status) params.set("status", status);
      if (q) params.set("q", q);
      const { data } = await api.get(`/municipal/complaints?${params.toString()}`);
      setItems(data.items ?? []);
    } catch (err) {
      setError(apiError(err));
    } finally {
      setLoading(false);
    }
  }, [status, q]);

  useEffect(() => {
    void load();
  }, [load]);

  useEffect(() => {
    if (!selected) return;
    api
      .get(`/municipal/complaints/${selected.id}`)
      .then(({ data }) => setSelected(data))
      .catch(() => undefined);
  }, [selected?.id]);

  const updateStatus = async (event: React.FormEvent) => {
    event.preventDefault();
    if (!selected) return;
    setSaving(true);
    setError(null);
    try {
      const { data } = await api.patch(`/municipal/complaints/${selected.id}`, {
        status: newStatus,
        notes,
      });
      setSelected(data);
      setItems((prev) => prev.map((item) => (item.id === data.id ? data : item)));
      setNotes("");
    } catch (err) {
      setError(apiError(err));
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="font-display text-3xl font-semibold text-white">Complaint queue</h1>
          <p className="mt-1 text-slate-400">Review, triage, reassign and close citizen reports.</p>
        </div>
        <Button variant="secondary" onClick={() => void load()}>
          <RefreshCw className="h-4 w-4" /> Refresh
        </Button>
      </div>

      <div className="flex flex-col gap-2 sm:flex-row">
        <div className="relative flex-1">
          <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-500" />
          <input
            value={q}
            onChange={(event) => setQ(event.target.value)}
            placeholder="Search complaint code or description"
            className="w-full rounded-xl border border-white/10 bg-night-800 py-2.5 pl-9 pr-3 text-sm text-white placeholder:text-slate-500 focus:border-brand-500 focus:outline-none"
          />
        </div>
        <select
          value={status}
          onChange={(event) => setStatus(event.target.value)}
          className="rounded-xl border border-white/10 bg-night-800 px-3 py-2.5 text-sm text-white focus:border-brand-500 focus:outline-none"
        >
          <option value="">All statuses</option>
          {STATUSES.map((option) => (
            <option key={option} value={option}>
              {option.replace(/_/g, " ")}
            </option>
          ))}
        </select>
      </div>

      {error ? <p className="text-sm text-rose-300">{error}</p> : null}
      {loading ? (
        <div className="flex min-h-[30vh] items-center justify-center">
          <Spinner className="h-8 w-8 text-brand-400" />
        </div>
      ) : items.length === 0 ? (
        <EmptyState title="No complaints found" hint="Adjust the search or status filter." />
      ) : (
        <div className="grid gap-4 lg:grid-cols-[1.4fr_1fr]">
          <div className="space-y-3">
            {items.map((complaint) => (
              <Card key={complaint.id} onClick={() => { setSelected(complaint); setNewStatus(complaint.status); setNotes(""); }}>
                <div className="flex flex-wrap items-center gap-2">
                  <span className="font-mono font-semibold text-white">{complaint.code}</span>
                  <Badge tone={tone(complaint.status)}>{complaint.status.replace(/_/g, " ")}</Badge>
                  <Badge tone="slate">{complaint.category.replace(/_/g, " ")}</Badge>
                  <Badge tone="slate">{complaint.priority}</Badge>
                </div>
                <p className="mt-1 text-sm text-slate-300">{complaint.streetlight_location ?? complaint.location_text}</p>
                <p className="line-clamp-2 text-sm text-slate-400">{complaint.description}</p>
                <p className="mt-2 text-xs text-slate-500">
                  Task {complaint.task_code ?? "—"} · {complaint.assigned_employee ?? "Unassigned"} ·{" "}
                  {complaint.created_at ? new Date(complaint.created_at).toLocaleString() : ""}
                </p>
              </Card>
            ))}
          </div>

          <div className="lg:sticky lg:top-6 lg:self-start">
            {selected ? (
              <Card>
                <CardTitle action={<Badge tone={tone(selected.status)}>{selected.status}</Badge>}>{selected.code}</CardTitle>
                <p className="text-sm text-slate-300">{selected.description}</p>
                <div className="mt-3 space-y-1 text-xs text-slate-400">
                  <p>Streetlight: {selected.streetlight_code ?? "—"}</p>
                  <p>Task: {selected.task_code ?? "—"} ({selected.task_status ?? "—"})</p>
                  <p>Assigned: {selected.assigned_employee ?? "Unassigned"}</p>
                  <p>Reporter: {selected.citizen_name ?? selected.citizen_email ?? "—"}</p>
                  <p>Location: {selected.location_text}</p>
                </div>
                {selected.photo_url ? (
                  <img src={selected.photo_url} alt="Complaint" className="mt-3 rounded-xl border border-white/10" />
                ) : null}

                <form onSubmit={updateStatus} className="mt-4 space-y-2 border-t border-white/10 pt-4">
                  <label className="block text-xs font-medium text-slate-400" htmlFor="cstatus">
                    Update status
                  </label>
                  <select
                    id="cstatus"
                    value={newStatus}
                    onChange={(event) => setNewStatus(event.target.value)}
                    className="w-full rounded-xl border border-white/10 bg-night-900 px-3 py-2 text-sm text-white focus:border-brand-500 focus:outline-none"
                  >
                    {STATUSES.map((option) => (
                      <option key={option} value={option}>
                        {option.replace(/_/g, " ")}
                      </option>
                    ))}
                  </select>
                  <textarea
                    value={notes}
                    onChange={(event) => setNotes(event.target.value)}
                    rows={2}
                    placeholder="Notes for the audit log"
                    className="w-full resize-none rounded-xl border border-white/10 bg-night-900 px-3 py-2 text-sm text-white focus:border-brand-500 focus:outline-none"
                  />
                  <Button size="sm" type="submit" disabled={saving}>
                    {saving ? <Spinner /> : "Update complaint"}
                  </Button>
                </form>

                <h4 className="mt-4 font-display text-sm font-semibold text-white">Timeline</h4>
                <ul className="mt-2 space-y-2">
                  {(selected.history ?? []).map((event, index) => (
                    <li key={`${event.at}-${event.type}-${index}`} className="border-l-2 border-brand-500/40 pl-2 text-xs">
                      <p className="font-medium text-slate-200">{event.title}</p>
                      <p className="text-slate-400">{event.detail}</p>
                      <p className="text-slate-500">{event.at ? new Date(event.at).toLocaleString() : ""}</p>
                    </li>
                  ))}
                </ul>
              </Card>
            ) : (
              <Card>
                <p className="text-sm text-slate-400">Select a complaint to inspect it.</p>
              </Card>
            )}
          </div>
        </div>
      )}
    </div>
  );
}