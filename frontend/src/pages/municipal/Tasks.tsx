import { useCallback, useEffect, useState } from "react";
import { RefreshCw, Repeat2, ShieldCheck } from "lucide-react";
import { api, apiError } from "../../api/client";
import { Badge, Button, Card, CardTitle, EmptyState, Spinner } from "../../components/ui";
import type { Task } from "../../types";

const STATUSES = ["assigned", "accepted", "in_progress", "pending_verification", "verified", "rejected"];

function tone(status: string) {
  if (status === "verified") return "green";
  if (status === "pending_verification") return "violet";
  if (status === "rejected") return "red";
  return "blue";
}

export function MunicipalTasks() {
  const [tasks, setTasks] = useState<Task[]>([]);
  const [status, setStatus] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [decision, setDecision] = useState<{ taskId: string; approve: boolean; notes: string } | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const params = new URLSearchParams();
      if (status) params.set("status", status);
      const { data } = await api.get(`/municipal/tasks?${params.toString()}`);
      setTasks(data.items ?? []);
    } catch (err) {
      setError(apiError(err));
    } finally {
      setLoading(false);
    }
  }, [status]);

  useEffect(() => {
    void load();
  }, [load]);

  const decide = async (event: React.FormEvent) => {
    event.preventDefault();
    if (!decision) return;
    setBusyId(decision.taskId);
    setError(null);
    try {
      const { data } = await api.post(`/municipal/tasks/${decision.taskId}/verify`, {
        approve: decision.approve,
        notes: decision.notes,
      });
      setTasks((prev) => prev.map((task) => (task.id === data.id ? data : task)));
      setDecision(null);
    } catch (err) {
      setError(apiError(err));
    } finally {
      setBusyId(null);
    }
  };

  const reassign = async (task: Task) => {
    setBusyId(task.id);
    setError(null);
    try {
      const { data } = await api.post(`/municipal/tasks/${task.id}/reassign`);
      setTasks((prev) => prev.map((item) => (item.id === data.task.id ? data.task : item)));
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
          <h1 className="font-display text-3xl font-semibold text-white">Maintenance tasks</h1>
          <p className="mt-1 text-slate-400">Verify completion evidence, reassign work and track attempts.</p>
        </div>
        <div className="flex gap-2">
          <select
            value={status}
            onChange={(event) => setStatus(event.target.value)}
            className="rounded-xl border border-white/10 bg-night-800 px-3 py-2 text-sm text-white focus:border-brand-500 focus:outline-none"
          >
            <option value="">All statuses</option>
            {STATUSES.map((option) => (
              <option key={option} value={option}>
                {option.replace(/_/g, " ")}
              </option>
            ))}
          </select>
          <Button variant="secondary" onClick={() => void load()}>
            <RefreshCw className="h-4 w-4" /> Refresh
          </Button>
        </div>
      </div>

      {error ? <p className="text-sm text-rose-300">{error}</p> : null}
      {loading ? (
        <div className="flex min-h-[30vh] items-center justify-center">
          <Spinner className="h-8 w-8 text-brand-400" />
        </div>
      ) : tasks.length === 0 ? (
        <EmptyState title="No tasks match this filter" hint="New complaints will create maintenance tasks automatically." />
      ) : (
        <div className="grid gap-4 lg:grid-cols-2">
          {tasks.map((task) => (
            <Card key={task.id}>
              <CardTitle
                action={
                  <div className="flex gap-1.5">
                    <Badge tone={tone(task.status)}>{task.status.replace(/_/g, " ")}</Badge>
                    <Badge tone="slate">{task.priority}</Badge>
                  </div>
                }
              >
                {task.code}
              </CardTitle>

              <div className="space-y-1 text-sm">
                <p className="text-slate-300">
                  <span className="text-slate-500">Streetlight:</span> {task.streetlight_code ?? "—"} ·{" "}
                  {task.streetlight_location ?? "—"}
                </p>
                <p className="text-slate-300">
                  <span className="text-slate-500">Complaint:</span> {task.complaint_code ?? "—"}
                </p>
                <p className="text-slate-300">
                  <span className="text-slate-500">Assigned:</span> {task.assigned_employee ?? "Unassigned"}
                </p>
              </div>

              {task.attempts.length > 1 ? (
                <div className="mt-3 rounded-xl bg-amber-500/10 px-3 py-2 text-xs text-amber-200">
                  {task.attempts.length} assignment attempts. Rejections:
                  <ul className="mt-1 space-y-1">
                    {task.attempts
                      .filter((attempt) => attempt.status === "rejected")
                      .map((attempt) => (
                        <li key={attempt.id}>
                          {attempt.employee_name} — {attempt.rejection_reason ?? "no reason"}
                        </li>
                      ))}
                  </ul>
                </div>
              ) : null}

              {task.evidence.length > 0 ? (
                <div className="mt-3 space-y-2">
                  {task.evidence.map((evidence) => (
                    <div key={evidence.id} className="flex items-start gap-3 rounded-xl border border-white/10 p-2">
                      <img src={evidence.file_url} alt="Completion" className="h-16 w-16 rounded-lg object-cover" />
                      <div className="min-w-0 flex-1 text-xs">
                        <p className="font-medium text-white">{evidence.file_name}</p>
                        <p className="text-slate-400">Assessment: {evidence.assessment_status}</p>
                        <p className="text-slate-400">Verification: {evidence.verification_status}</p>
                        {evidence.ai_assessment ? <p className="mt-1 text-slate-400">{evidence.ai_assessment}</p> : null}
                      </div>
                      <Badge tone={evidence.verification_status === "verified" ? "green" : "violet"}>
                        {evidence.verification_status}
                      </Badge>
                    </div>
                  ))}
                </div>
              ) : null}

              <div className="mt-4 flex flex-wrap gap-2">
                {task.status === "pending_verification" ? (
                  <>
                    <Button
                      size="sm"
                      onClick={() => setDecision({ taskId: task.id, approve: true, notes: "" })}
                      disabled={busyId === task.id}
                    >
                      <ShieldCheck className="h-4 w-4" /> Approve
                    </Button>
                    <Button
                      size="sm"
                      variant="danger"
                      onClick={() => setDecision({ taskId: task.id, approve: false, notes: "" })}
                      disabled={busyId === task.id}
                    >
                      Reject
                    </Button>
                  </>
                ) : null}
                <Button
                  size="sm"
                  variant="secondary"
                  onClick={() => void reassign(task)}
                  disabled={busyId === task.id}
                >
                  {busyId === task.id ? <Spinner /> : <><Repeat2 className="h-4 w-4" /> Reassign</>}
                </Button>
              </div>
            </Card>
          ))}
        </div>
      )}

      <Card className="max-w-xl">
        <CardTitle>Verification decision</CardTitle>
        {decision ? (
          <form onSubmit={decide} className="space-y-3">
            <p className="text-sm text-slate-400">
              {decision.approve ? "Approve" : "Reject"} completion evidence for this task? A photograph is
              reviewed by a municipal officer; approval marks the repair verified.
            </p>
            <textarea
              value={decision.notes}
              onChange={(event) =>
                setDecision((current) => (current ? { ...current, notes: event.target.value } : current))
              }
              rows={3}
              placeholder="Optional decision notes"
              className="w-full resize-none rounded-xl border border-white/10 bg-night-900 px-3 py-2.5 text-white focus:border-brand-500 focus:outline-none"
            />
            <div className="flex justify-end gap-2">
              <Button type="button" variant="secondary" onClick={() => setDecision(null)}>
                Cancel
              </Button>
              <Button type="submit" variant={decision.approve ? "primary" : "danger"} disabled={busyId === decision.taskId}>
                {busyId === decision.taskId ? <Spinner /> : decision.approve ? "Confirm approval" : "Confirm rejection"}
              </Button>
            </div>
          </form>
        ) : (
          <p className="text-sm text-slate-400">Choose approve or rejection on a pending task.</p>
        )}
      </Card>
    </div>
  );
}