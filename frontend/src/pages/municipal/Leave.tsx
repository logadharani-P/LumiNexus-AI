import { useCallback, useEffect, useState } from "react";
import { CheckCheck, RefreshCw, X } from "lucide-react";
import { api, apiError } from "../../api/client";
import { Badge, Button, Card, CardTitle, EmptyState, Spinner } from "../../components/ui";
import type { LeaveRequest } from "../../types";

function emailTone(status: string) {
  if (status === "sent") return "green";
  if (status === "skipped") return "amber";
  if (status === "failed") return "red";
  return "slate";
}

export function MunicipalLeave() {
  const [items, setItems] = useState<LeaveRequest[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [notes, setNotes] = useState<Record<string, string>>({});

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const { data } = await api.get("/municipal/leave");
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

  const decide = async (leave: LeaveRequest, decision: "approved" | "rejected") => {
    setBusyId(leave.id);
    setError(null);
    try {
      const { data } = await api.post(`/municipal/leave/${leave.id}/decision`, {
        decision,
        note: notes[leave.id] ?? "",
      });
      setItems((prev) => prev.map((item) => (item.id === data.id ? data : item)));
    } catch (err) {
      setError(apiError(err));
    } finally {
      setBusyId(null);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="font-display text-3xl font-semibold text-white">Leave requests</h1>
          <p className="mt-1 text-slate-400">Review employee requests and record decisions.</p>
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
        <EmptyState title="No leave requests" hint="Requests from employees will appear here." />
      ) : (
        <div className="grid gap-4 lg:grid-cols-2">
          {items.map((leave) => (
            <Card key={leave.id}>
              <div className="flex flex-wrap items-center justify-between gap-2">
                <p className="font-medium text-white">{leave.employee_name ?? "Employee"}</p>
                <div className="flex gap-1.5">
                  <Badge tone={leave.status === "approved" ? "green" : leave.status === "rejected" ? "red" : "amber"}>
                    {leave.status}
                  </Badge>
                  <Badge tone={emailTone(leave.email_status)}>email: {leave.email_status}</Badge>
                </div>
              </div>
              <p className="mt-1 text-sm text-slate-300">
                {leave.start_date} → {leave.end_date}
              </p>
              <p className="mt-2 text-sm text-slate-400">{leave.reason}</p>
              <div className="mt-3 flex flex-col gap-2 border-t border-white/10 pt-3 sm:flex-row sm:items-center">
                <input
                  value={notes[leave.id] ?? ""}
                  onChange={(event) => setNotes((prev) => ({ ...prev, [leave.id]: event.target.value }))}
                  placeholder="Decision note (optional)"
                  className="flex-1 rounded-xl border border-white/10 bg-night-900 px-3 py-2 text-sm text-white focus:border-brand-500 focus:outline-none"
                />
                <div className="flex gap-2">
                  <Button
                    size="sm"
                    onClick={() => void decide(leave, "approved")}
                    disabled={busyId === leave.id || leave.status !== "pending"}
                  >
                    <CheckCheck className="h-4 w-4" /> Approve
                  </Button>
                  <Button
                    size="sm"
                    variant="danger"
                    onClick={() => void decide(leave, "rejected")}
                    disabled={busyId === leave.id || leave.status !== "pending"}
                  >
                    <X className="h-4 w-4" /> Reject
                  </Button>
                </div>
              </div>
              <p className="mt-2 text-xs text-slate-500">
                Requested {new Date(leave.created_at).toLocaleString()}
                {leave.decided_at ? ` · Decided ${new Date(leave.decided_at).toLocaleString()}` : ""}
              </p>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}