import { useCallback, useEffect, useState } from "react";
import { ChevronDown, MapPin, MessageSquareWarning, RefreshCw } from "lucide-react";
import { api, apiError } from "../../api/client";
import { Badge, Button, Card, CardTitle, EmptyState, Spinner } from "../../components/ui";
import type { Complaint, HistoryEvent } from "../../types";

const OPEN = new Set(["new", "triaged", "assigned", "in_progress", "pending_unassigned", "pending_verification"]);

function statusTone(status: string) {
  if (OPEN.has(status)) return "amber";
  if (status === "verified" || status === "closed") return "green";
  if (status === "duplicate") return "slate";
  return "red";
}

function timeline(events: HistoryEvent[]) {
  return events.map((event, index) => (
    <li key={`${event.at}-${event.type}-${index}`} className="flex gap-3">
      <span className="mt-1 h-2 w-2 shrink-0 rounded-full bg-brand-400" />
      <div>
        <p className="text-sm font-medium text-white">{event.title}</p>
        <p className="text-xs text-slate-400">{event.detail}</p>
        <p className="text-[11px] text-slate-500">{event.at ? new Date(event.at).toLocaleString() : ""}</p>
      </div>
    </li>
  ));
}

export function CitizenComplaints() {
  const [complaints, setComplaints] = useState<Complaint[]>([]);
  const [selected, setSelected] = useState<Complaint | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [filter, setFilter] = useState("all");

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const { data } = await api.get("/complaints/mine");
      setComplaints(data.complaints ?? []);
    } catch (err) {
      setError(apiError(err));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  useEffect(() => {
    if (!selected) return;
    api
      .get(`/complaints/${selected.id}`)
      .then(({ data }) => setSelected(data))
      .catch(() => undefined);
  }, [selected?.id]);

  const visible = complaints.filter(
    (complaint) => filter === "all" || (filter === "open" ? OPEN.has(complaint.status) : complaint.status === filter),
  );

  if (loading) {
    return (
      <div className="flex min-h-[50vh] items-center justify-center">
        <Spinner className="h-8 w-8 text-brand-400" />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="font-display text-3xl font-semibold text-white">My complaints</h1>
          <p className="mt-1 text-slate-400">Status, assigned employee and the full audit trail.</p>
        </div>
        <Button variant="secondary" onClick={() => void load()}>
          <RefreshCw className="h-4 w-4" /> Refresh
        </Button>
      </div>

      <div className="flex flex-wrap gap-2">
        {["all", "open", "pending_verification", "verified", "closed", "duplicate"].map((value) => (
          <button
            key={value}
            onClick={() => setFilter(value)}
            className={`rounded-full border px-3 py-1.5 text-sm transition ${
              filter === value
                ? "border-brand-500 bg-brand-600/20 text-white"
                : "border-white/10 text-slate-400 hover:border-white/25 hover:text-white"
            }`}
          >
            {value.replace(/_/g, " ")}
          </button>
        ))}
      </div>

      {error ? <p className="text-sm text-rose-300">{error}</p> : null}

      {visible.length === 0 ? (
        <EmptyState title="No complaints match this filter" hint="Report a new fault from the report page." />
      ) : (
        <div className="grid gap-4 lg:grid-cols-[1.4fr_0.9fr]">
          <div className="space-y-3">
            {visible.map((complaint) => (
              <Card key={complaint.id} onClick={() => setSelected(complaint)}>
                <div className="flex flex-col gap-2 sm:flex-row sm:items-start sm:justify-between">
                  <div className="min-w-0">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-mono font-semibold text-white">{complaint.code}</span>
                      <Badge tone={statusTone(complaint.status)}>{complaint.status.replace(/_/g, " ")}</Badge>
                      <Badge tone="slate">{complaint.category.replace(/_/g, " ")}</Badge>
                    </div>
                    <p className="mt-1 flex items-center gap-1.5 text-sm text-slate-300">
                      <MapPin className="h-3.5 w-3.5 shrink-0" />
                      {complaint.streetlight_location ?? complaint.location_text}
                      {complaint.streetlight_code ? ` · ${complaint.streetlight_code}` : ""}
                    </p>
                    <p className="mt-1 line-clamp-2 text-sm text-slate-400">{complaint.description}</p>
                    <p className="mt-2 text-xs text-slate-500">
                      {complaint.task_code ?? "No task"} · {complaint.assigned_employee ?? "Unassigned"} ·{" "}
                      {complaint.created_at ? new Date(complaint.created_at).toLocaleDateString() : ""}
                    </p>
                  </div>
                  <ChevronDown className="h-4 w-4 shrink-0 text-slate-500" />
                </div>
              </Card>
            ))}
          </div>

          <div className="lg:sticky lg:top-6 lg:self-start">
            {selected ? (
              <Card>
                <CardTitle action={<Badge tone={statusTone(selected.status)}>{selected.status}</Badge>}>
                  {selected.code}
                </CardTitle>
                <p className="text-sm text-slate-300">{selected.description}</p>
                <div className="mt-3 space-y-1 text-xs text-slate-400">
                  <p>Streetlight: {selected.streetlight_code ?? "—"}</p>
                  <p>Task: {selected.task_code ?? "—"} ({selected.task_status ?? "—"})</p>
                  <p>Assigned: {selected.assigned_employee ?? "Unassigned"}</p>
                  <p>Location: {selected.location_text}</p>
                </div>
                {selected.photo_url ? (
                  <img src={selected.photo_url} alt="Complaint" className="mt-3 rounded-xl border border-white/10" />
                ) : null}
                <h4 className="mt-4 font-display text-sm font-semibold text-white">Timeline</h4>
                <ul className="mt-2 space-y-3">{timeline(selected.history ?? [])}</ul>
              </Card>
            ) : (
              <Card>
                <p className="flex items-center gap-2 text-sm text-slate-400">
                  <MessageSquareWarning className="h-4 w-4 text-brand-300" />
                  Select a complaint to see its history.
                </p>
              </Card>
            )}
          </div>
        </div>
      )}
    </div>
  );
}