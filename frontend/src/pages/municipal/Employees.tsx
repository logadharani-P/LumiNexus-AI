import { useCallback, useEffect, useState } from "react";
import { RefreshCw, ShieldAlert, Wrench } from "lucide-react";
import { api, apiError } from "../../api/client";
import { Badge, Button, Card, CardTitle, EmptyState, Spinner } from "../../components/ui";
import type { Employee } from "../../types";

export function MunicipalEmployees() {
  const [employees, setEmployees] = useState<Employee[]>([]);
  const [selected, setSelected] = useState<Employee | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const { data } = await api.get("/municipal/employees");
      setEmployees(data.items ?? []);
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
      .get(`/municipal/employees/${selected.user_id}`)
      .then(({ data }) => setSelected(data))
      .catch(() => undefined);
  }, [selected?.user_id]);

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="font-display text-3xl font-semibold text-white">Employees</h1>
          <p className="mt-1 text-slate-400">Workload, availability and rejection history.</p>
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
      ) : employees.length === 0 ? (
        <EmptyState title="No employees" hint="Employees appear after seeding or registration." />
      ) : (
        <div className="grid gap-4 lg:grid-cols-[1.4fr_1fr]">
          <div className="grid gap-3 sm:grid-cols-2">
            {employees.map((employee) => (
              <Card key={employee.id} onClick={() => setSelected(employee)}>
                <div className="flex flex-wrap items-center gap-2">
                  <span className="font-mono font-semibold text-white">{employee.employee_code}</span>
                  <Badge tone={employee.availability === "available" ? "green" : "amber"}>{employee.availability}</Badge>
                  <Badge tone="slate">{employee.department}</Badge>
                </div>
                <p className="mt-1 font-medium text-white">{employee.full_name}</p>
                <p className="text-xs text-slate-400">{employee.service_area}</p>
                <div className="mt-3 grid grid-cols-3 gap-2 text-center text-xs">
                  <div className="rounded-lg bg-white/5 p-2">
                    <p className="text-lg font-semibold text-white">{employee.active_tasks}</p>
                    <p className="text-slate-400">active</p>
                  </div>
                  <div className="rounded-lg bg-white/5 p-2">
                    <p className="text-lg font-semibold text-emerald-300">{employee.completed_tasks}</p>
                    <p className="text-slate-400">done</p>
                  </div>
                  <div className="rounded-lg bg-white/5 p-2">
                    <p className="text-lg font-semibold text-amber-300">{employee.rejected_tasks}</p>
                    <p className="text-slate-400">rejected</p>
                  </div>
                </div>
                <div className="mt-3 flex flex-wrap gap-1">
                  {employee.skills.slice(0, 4).map((skill) => (
                    <Badge key={skill} tone="slate">
                      {skill}
                    </Badge>
                  ))}
                </div>
              </Card>
            ))}
          </div>

          <div className="lg:sticky lg:top-6 lg:self-start">
            {selected ? (
              <Card>
                <CardTitle action={<Badge tone="slate">{selected.employee_code}</Badge>}>{selected.full_name}</CardTitle>
                <p className="text-sm text-slate-300">{selected.email}</p>
                <div className="mt-3 grid grid-cols-2 gap-2 text-xs">
                  <div className="rounded-xl bg-white/5 p-3">
                    <p className="text-slate-400">Active tasks</p>
                    <p className="text-xl font-semibold text-white">{selected.active_tasks}</p>
                  </div>
                  <div className="rounded-xl bg-white/5 p-3">
                    <p className="text-slate-400">Completed</p>
                    <p className="text-xl font-semibold text-white">{selected.completed_tasks}</p>
                  </div>
                  <div className="rounded-xl bg-white/5 p-3">
                    <p className="text-slate-400">Rejections</p>
                    <p className="text-xl font-semibold text-amber-300">{selected.rejected_tasks}</p>
                  </div>
                  <div className="rounded-xl bg-white/5 p-3">
                    <p className="text-slate-400">Pending leave</p>
                    <p className="text-xl font-semibold text-white">{selected.pending_leave_requests}</p>
                  </div>
                </div>
                <div className="mt-3 flex items-center gap-2 text-xs text-slate-400">
                  <Wrench className="h-4 w-4 text-brand-300" />
                  {selected.skills.join(", ")}
                </div>
                <h4 className="mt-4 font-display text-sm font-semibold text-white">Assignment history</h4>
                <ul className="mt-2 space-y-2">
                  {(selected.assignment_history ?? []).map((entry, index) => (
                    <li key={`${entry.task_code}-${entry.attempt_no}-${index}`} className="flex items-start justify-between gap-2 rounded-lg bg-white/5 px-3 py-2 text-xs">
                      <span>
                        <span className="font-mono text-white">{entry.task_code ?? "—"}</span> · attempt {entry.attempt_no} ·{" "}
                        {entry.status}
                        {entry.reason ? <span className="block text-amber-300">Reason: {entry.reason}</span> : null}
                      </span>
                      <span className="text-slate-500">
                        {entry.responded_at ? new Date(entry.responded_at).toLocaleDateString() : ""}
                      </span>
                    </li>
                  ))}
                  {selected.assignment_history?.length === 0 ? (
                    <li className="text-xs text-slate-500">No assignment history yet.</li>
                  ) : null}
                </ul>
                <div className="mt-3 flex items-center gap-1.5 text-xs text-slate-500">
                  <ShieldAlert className="h-3.5 w-3.5" /> Rejections count toward the 3-attempt escalation limit.
                </div>
              </Card>
            ) : (
              <Card>
                <p className="text-sm text-slate-400">Select an employee to see details.</p>
              </Card>
            )}
          </div>
        </div>
      )}
    </div>
  );
}