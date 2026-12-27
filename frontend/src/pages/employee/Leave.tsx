import { useCallback, useEffect, useState } from "react";
import { CalendarDays, Mail, Loader2, RefreshCw, Send } from "lucide-react";
import { api, apiError } from "../../api/client";
import { Badge, Button, Card, CardTitle, EmptyState, Spinner } from "../../components/ui";
import type { LeaveRequest } from "../../types";

function emailTone(status: string) {
  if (status === "sent") return "green";
  if (status === "skipped") return "amber";
  if (status === "failed") return "red";
  return "slate";
}

export function EmployeeLeave() {
  const [leaves, setLeaves] = useState<LeaveRequest[]>([]);
  const [start, setStart] = useState("");
  const [end, setEnd] = useState("");
  const [reason, setReason] = useState("");
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [sendingId, setSendingId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const { data } = await api.get("/employee/leave/mine");
      setLeaves(data.leave_requests ?? []);
    } catch (err) {
      setError(apiError(err));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const create = async (event: React.FormEvent) => {
    event.preventDefault();
    setError(null);
    if (reason.trim().length < 10) {
      setError("Please provide a reason of at least 10 characters.");
      return;
    }
    if (!start || !end) {
      setError("Please select both start and end dates.");
      return;
    }
    if (end < start) {
      setError("The end date must be on or after the start date.");
      return;
    }
    setSubmitting(true);
    try {
      await api.post("/employee/leave", { start_date: start, end_date: end, reason });
      setReason("");
      setStart("");
      setEnd("");
      await load();
    } catch (err) {
      setError(apiError(err));
    } finally {
      setSubmitting(false);
    }
  };

  const send = async (leave: LeaveRequest) => {
    setSendingId(leave.id);
    setError(null);
    try {
      await api.post(`/employee/leave/${leave.id}/send`);
      await load();
    } catch (err) {
      setError(apiError(err));
    } finally {
      setSendingId(null);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="font-display text-3xl font-semibold text-white">Leave requests</h1>
        <p className="mt-1 text-slate-400">
          Create a request, review the email draft, and confirm before it is sent to the municipality.
        </p>
      </div>

      <Card>
        <CardTitle>New leave request</CardTitle>
        <form onSubmit={create} className="grid gap-3 sm:grid-cols-2">
          <div>
            <label className="mb-1 block text-sm font-medium text-slate-300" htmlFor="start">
              Start date
            </label>
            <input
              id="start"
              type="date"
              value={start}
              onChange={(event) => setStart(event.target.value)}
              required
              className="w-full rounded-xl border border-white/10 bg-night-900 px-3 py-2.5 text-white focus:border-brand-500 focus:outline-none"
            />
          </div>
          <div>
            <label className="mb-1 block text-sm font-medium text-slate-300" htmlFor="end">
              End date
            </label>
            <input
              id="end"
              type="date"
              value={end}
              onChange={(event) => setEnd(event.target.value)}
              required
              className="w-full rounded-xl border border-white/10 bg-night-900 px-3 py-2.5 text-white focus:border-brand-500 focus:outline-none"
            />
          </div>
          <div className="sm:col-span-2">
            <label className="mb-1 block text-sm font-medium text-slate-300" htmlFor="reason">
              Reason (at least 10 characters)
            </label>
            <textarea
              id="reason"
              value={reason}
              onChange={(event) => setReason(event.target.value)}
              required
              minLength={10}
              rows={3}
              placeholder="Family appointment in another city for two days."
              className="w-full resize-none rounded-xl border border-white/10 bg-night-900 px-3 py-2.5 text-white focus:border-brand-500 focus:outline-none"
            />
          </div>
          {error ? <p className="text-sm text-rose-300 sm:col-span-2">{error}</p> : null}
          <div className="sm:col-span-2 flex justify-end">
            <Button type="submit" disabled={submitting}>
              {submitting ? <Spinner /> : <><CalendarDays className="h-4 w-4" /> Create request</>}
            </Button>
          </div>
        </form>
        <p className="mt-3 flex items-center gap-1.5 text-xs text-slate-500">
          <Mail className="h-3.5 w-3.5" /> A draft email is created. Nothing is sent until you confirm.
        </p>
      </Card>

      <div className="flex items-center justify-between">
        <h2 className="font-display text-xl font-semibold text-white">Your requests</h2>
        <Button variant="secondary" size="sm" onClick={() => void load()}>
          <RefreshCw className="h-4 w-4" /> Refresh
        </Button>
      </div>

      {loading ? (
        <div className="flex min-h-[30vh] items-center justify-center">
          <Spinner className="h-8 w-8 text-brand-400" />
        </div>
      ) : leaves.length === 0 ? (
        <EmptyState title="No leave requests" hint="Create your first request above." />
      ) : (
        <div className="grid gap-4 lg:grid-cols-2">
          {leaves.map((leave) => (
            <Card key={leave.id}>
              <div className="flex flex-wrap items-center justify-between gap-2">
                <p className="font-mono font-semibold text-white">
                  {leave.start_date} → {leave.end_date}
                </p>
                <div className="flex gap-1.5">
                  <Badge tone={leave.status === "approved" ? "green" : leave.status === "rejected" ? "red" : "amber"}>
                    {leave.status}
                  </Badge>
                  <Badge tone={emailTone(leave.email_status)}>email: {leave.email_status}</Badge>
                </div>
              </div>
              <p className="mt-2 text-sm text-slate-300">{leave.reason}</p>
              {leave.decision_note ? <p className="mt-2 text-xs text-slate-400">Decision note: {leave.decision_note}</p> : null}
              <div className="mt-3 flex items-center justify-between">
                <p className="text-xs text-slate-500">Requested {new Date(leave.created_at).toLocaleString()}</p>
                {leave.status === "pending" && (leave.email_status === "draft" || leave.email_status === "pending") ? (
                  <Button size="sm" onClick={() => void send(leave)} disabled={sendingId === leave.id}>
                    {sendingId === leave.id ? <Spinner /> : <><Send className="h-4 w-4" /> Confirm &amp; send</>}
                  </Button>
                ) : null}
              </div>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}