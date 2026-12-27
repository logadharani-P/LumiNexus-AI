import { useCallback, useEffect, useState } from "react";
import { CheckCircle2, Clock, FileUp, Loader2, RefreshCw, ShieldCheck, XCircle } from "lucide-react";
import { api, apiError } from "../../api/client";
import { Badge, Button, Card, CardTitle, EmptyState, Modal, Spinner } from "../../components/ui";
import type { Task } from "../../types";

const toneFor = (status: string) => {
  if (["accepted", "in_progress"].includes(status)) return "blue";
  if (status === "pending_verification") return "violet";
  if (status === "verified") return "green";
  if (status === "assigned") return "amber";
  return "slate";
};

export function EmployeeTasks() {
  const [tasks, setTasks] = useState<Task[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [rejectTarget, setRejectTarget] = useState<Task | null>(null);
  const [reason, setReason] = useState("");
  const [completeTarget, setCompleteTarget] = useState<Task | null>(null);
  const [notes, setNotes] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const { data } = await api.get("/employee/tasks/mine");
      setTasks(data.tasks ?? []);
    } catch (err) {
      setError(apiError(err));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const run = async (task: Task, action: "accept" | "start" | "reject" | "complete", payload?: unknown, form?: FormData) => {
    setBusy(task.id);
    setActionError(null);
    try {
      let response;
      if (form) {
        response = await api.post(`/employee/tasks/${task.id}/${action}`, form, {
          headers: { "Content-Type": "multipart/form-data" },
        });
      } else {
        response = await api.post(`/employee/tasks/${task.id}/${action}`, payload ?? {});
      }
      const updated = action === "reject" ? response.data.task : response.data;
      setTasks((prev) => prev.map((item) => (item.id === task.id ? updated : item)));
      if (action === "accept") setRejectTarget(null);
      if (action === "reject") {
        setRejectTarget(null);
        setReason("");
      }
      if (action === "complete") setCompleteTarget(null);
    } catch (err) {
      setActionError(apiError(err));
    } finally {
      setBusy(null);
    }
  };

  const submitReject = (event: React.FormEvent) => {
    event.preventDefault();
    if (!rejectTarget) return;
    if (reason.trim().length < 10) {
      setActionError("A rejection reason of at least 10 characters is required.");
      return;
    }
    void run(rejectTarget, "reject", { reason, category: "other" });
  };

  const submitComplete = (event: React.FormEvent) => {
    event.preventDefault();
    if (!completeTarget || !file) return;
    if (notes.trim().length < 5) {
      setActionError("Please add completion notes (at least 5 characters).");
      return;
    }
    const form = new FormData();
    form.append("notes", notes);
    form.append("file", file);
    void run(completeTarget, "complete", undefined, form);
  };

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
          <h1 className="font-display text-3xl font-semibold text-white">My tasks</h1>
          <p className="mt-1 text-slate-400">Accept, progress, complete and submit evidence for your assignments.</p>
        </div>
        <Button variant="secondary" onClick={() => void load()}>
          <RefreshCw className="h-4 w-4" /> Refresh
        </Button>
      </div>

      {error ? <p className="text-sm text-rose-300">{error}</p> : null}

      {tasks.length === 0 ? (
        <EmptyState title="No active assignments" hint="New tasks will appear here once assigned to you." />
      ) : (
        <div className="grid gap-4 lg:grid-cols-2">
          {tasks.map((task) => (
            <Card key={task.id}>
              <CardTitle
                action={
                  <div className="flex gap-1.5">
                    <Badge tone={toneFor(task.status)}>{task.status.replace(/_/g, " ")}</Badge>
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
                  Attempt {task.attempts.length} of this job. Previous rejections are on record.
                </div>
              ) : null}

              {task.evidence.length > 0 ? (
                <div className="mt-3 space-y-2">
                  {task.evidence.map((evidence) => (
                    <div key={evidence.id} className="flex items-center gap-3 rounded-xl border border-white/10 p-2">
                      <img src={evidence.file_url} alt="Completion" className="h-14 w-14 rounded-lg object-cover" />
                      <div className="min-w-0 flex-1 text-xs">
                        <p className="font-medium text-white">{evidence.file_name}</p>
                        <p className="text-slate-400">
                          Assessment: {evidence.assessment_status} · Verification: {evidence.verification_status}
                        </p>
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
                {task.status === "assigned" || task.status === "pending" ? (
                  <Button size="sm" disabled={busy === task.id} onClick={() => void run(task, "accept")}>
                    {busy === task.id ? <Spinner /> : <><CheckCircle2 className="h-4 w-4" /> Accept</>}
                  </Button>
                ) : null}
                {["accepted", "in_progress"].includes(task.status) ? (
                  <Button size="sm" variant="secondary" disabled={busy === task.id} onClick={() => void run(task, "start")}>
                    {busy === task.id ? <Spinner /> : <><Clock className="h-4 w-4" /> Start work</>}
                  </Button>
                ) : null}
                {["accepted", "in_progress"].includes(task.status) && task.evidence.length === 0 ? (
                  <Button size="sm" onClick={() => { setCompleteTarget(task); setNotes(""); setFile(null); setActionError(null); }}>
                    <FileUp className="h-4 w-4" /> Complete with photo
                  </Button>
                ) : null}
                {task.status === "pending_verification" ? (
                  <Badge tone="violet">
                    <ShieldCheck className="mr-1 h-3 w-3" /> Awaiting municipal verification
                  </Badge>
                ) : null}
                <Button size="sm" variant="ghost" disabled={busy === task.id} onClick={() => { setRejectTarget(task); setReason(""); setActionError(null); }}>
                  <XCircle className="h-4 w-4" /> Reject
                </Button>
              </div>

              {actionError && rejectTarget?.id === task.id ? <p className="mt-2 text-xs text-rose-300">{actionError}</p> : null}
            </Card>
          ))}
        </div>
      )}

      <Modal open={!!rejectTarget} onClose={() => setRejectTarget(null)} title="Reject assignment">
        <form onSubmit={submitReject} className="space-y-3">
          <p className="text-sm text-slate-400">
            Rejecting {rejectTarget?.code} requires a reason of at least 10 characters. The task will be
            reassigned to another eligible employee or escalated to municipal review.
          </p>
          <textarea
            value={reason}
            onChange={(event) => setReason(event.target.value)}
            rows={3}
            placeholder="I am not certified for structural pole work in this area and am unavailable today."
            className="w-full resize-none rounded-xl border border-white/10 bg-night-900 px-3 py-2.5 text-white focus:border-brand-500 focus:outline-none"
          />
          {actionError ? <p className="text-sm text-rose-300">{actionError}</p> : null}
          <div className="flex justify-end gap-2">
            <Button type="button" variant="secondary" onClick={() => setRejectTarget(null)}>
              Cancel
            </Button>
            <Button type="submit" variant="danger" disabled={busy === rejectTarget?.id}>
              {busy === rejectTarget?.id ? <Spinner /> : "Record rejection"}
            </Button>
          </div>
        </form>
      </Modal>

      <Modal open={!!completeTarget} onClose={() => setCompleteTarget(null)} title="Complete task with evidence">
        <form onSubmit={submitComplete} className="space-y-3">
          <p className="text-sm text-slate-400">
            Upload a completion photograph and add notes. The task will enter pending verification and a
            municipal officer must approve it before the streetlight is marked repaired.
          </p>
          <div>
            <label className="mb-1 block text-sm font-medium text-slate-300" htmlFor="notes">
              Completion notes
            </label>
            <textarea
              id="notes"
              value={notes}
              onChange={(event) => setNotes(event.target.value)}
              rows={3}
              className="w-full resize-none rounded-xl border border-white/10 bg-night-900 px-3 py-2.5 text-white focus:border-brand-500 focus:outline-none"
            />
          </div>
          <div>
            <label className="mb-1 block text-sm font-medium text-slate-300" htmlFor="file">
              Completion photograph
            </label>
            <input
              id="file"
              type="file"
              accept="image/jpeg,image/png,image/webp"
              onChange={(event) => setFile(event.target.files?.[0] ?? null)}
              className="w-full text-sm text-slate-400 file:mr-3 file:rounded-lg file:border-0 file:bg-night-700 file:px-3 file:py-1.5 file:text-white"
            />
          </div>
          {actionError ? <p className="text-sm text-rose-300">{actionError}</p> : null}
          <div className="flex justify-end gap-2">
            <Button type="button" variant="secondary" onClick={() => setCompleteTarget(null)}>
              Cancel
            </Button>
            <Button type="submit" disabled={busy === completeTarget?.id || !file}>
              {busy === completeTarget?.id ? <Spinner /> : <><UploadIcon /> Submit evidence</>}
            </Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}

function UploadIcon() {
  return <FileUp className="h-4 w-4" />;
}