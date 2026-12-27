import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { AlertTriangle, Bot, ClipboardList, MapPin, Radio, Sparkles, Upload, Zap } from "lucide-react";
import { api, apiError } from "../../api/client";
import { useAuth } from "../../auth/AuthContext";
import { Badge, Button, Card, CardTitle, EmptyState, Spinner, Stat } from "../../components/ui";
import type { Complaint, Notification } from "../../types";

const OPEN = new Set(["new", "triaged", "assigned", "in_progress", "pending_unassigned", "pending_verification"]);

function statusTone(status: string) {
  if (OPEN.has(status)) return "amber";
  if (status === "verified" || status === "closed") return "green";
  if (status === "duplicate") return "slate";
  return "red";
}

export function CitizenDashboard() {
  const { user } = useAuth();
  const [complaints, setComplaints] = useState<Complaint[]>([]);
  const [notifications, setNotifications] = useState<Notification[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [refreshKey, setRefreshKey] = useState(0);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [complaintsResponse, notificationsResponse] = await Promise.all([
        api.get("/complaints/mine"),
        api.get("/notifications"),
      ]);
      setComplaints(complaintsResponse.data.complaints ?? []);
      setNotifications(notificationsResponse.data.notifications ?? []);
    } catch (err) {
      setError(apiError(err));
    } finally {
      setLoading(false);
    }
  }, [refreshKey]);

  useEffect(() => {
    void load();
  }, [load]);

  const open = complaints.filter((complaint) => OPEN.has(complaint.status));
  const recent = [...complaints].sort((a, b) => (b.created_at ?? "").localeCompare(a.created_at ?? "")).slice(0, 5);
  const unread = notifications.filter((notification) => !notification.is_read).length;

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
          <h1 className="font-display text-3xl font-semibold text-white">Namaskaram, {user?.full_name.split(" ")[0]}</h1>
          <p className="mt-1 text-slate-400">Track your streetlight reports and municipal updates in one place.</p>
        </div>
        <Link to="/citizen/report">
          <Button>
            <Zap className="h-4 w-4" /> Report a fault
          </Button>
        </Link>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Stat label="Total complaints" value={complaints.length} hint="All your reports" />
        <Stat label="Open" value={open.length} hint="Awaiting action" tone="text-amber-300" />
        <Stat
          label="Pending verification"
          value={complaints.filter((complaint) => complaint.status === "pending_verification").length}
          hint="Awaiting municipal review"
          tone="text-violet-300"
        />
        <Stat label="Unread notifications" value={unread} hint="Updates and decisions" />
      </div>

      <div className="grid gap-4 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardTitle
            action={
              <Link to="/citizen/complaints" className="text-sm font-medium text-brand-300 hover:text-brand-200">
                View all
              </Link>
            }
          >
            Recent complaints
          </CardTitle>
          {recent.length === 0 ? (
            <EmptyState title="No complaints yet" hint="Report the first streetlight issue and track it here." />
          ) : (
            <div className="divide-y divide-white/5">
              {recent.map((complaint) => (
                <Link
                  key={complaint.id}
                  to="/citizen/complaints"
                  className="flex flex-col gap-2 py-3 transition hover:bg-white/[0.03] sm:flex-row sm:items-center sm:justify-between"
                >
                  <div className="min-w-0">
                    <div className="flex items-center gap-2">
                      <span className="font-mono text-sm font-semibold text-white">{complaint.code}</span>
                      <Badge tone={statusTone(complaint.status)}>{complaint.status.replace(/_/g, " ")}</Badge>
                    </div>
                    <p className="mt-1 truncate text-sm text-slate-300">{complaint.streetlight_location ?? complaint.location_text}</p>
                    <p className="text-xs text-slate-500">
                      {complaint.task_code ?? "No task assigned"} · {new Date(complaint.created_at ?? "").toLocaleDateString()}
                    </p>
                  </div>
                  <div className="flex items-center gap-2 text-xs text-slate-400">
                    <MapPin className="h-3.5 w-3.5" />
                    {complaint.assigned_employee ?? "Unassigned"}
                  </div>
                </Link>
              ))}
            </div>
          )}
        </Card>

        <div className="space-y-4">
          <Card>
            <CardTitle action={<Sparkles className="h-4 w-4 text-brand-300" />}>Ask the assistant</CardTitle>
            <p className="text-sm text-slate-400">
              Describe the fault in plain language (Tamil or English) and the assistant will find the
              streetlight, register the complaint and explain the assignment.
            </p>
            <div className="mt-3 flex items-center gap-2 rounded-xl bg-night-900/60 p-3 text-xs text-slate-400">
              <Bot className="h-4 w-4 text-brand-300" />
              Use the floating assistant button (bottom right).
            </div>
          </Card>
          <Card>
            <CardTitle>Notifications</CardTitle>
            {notifications.length === 0 ? (
              <p className="text-sm text-slate-400">No notifications yet.</p>
            ) : (
              <ul className="space-y-2">
                {notifications.slice(0, 4).map((notification) => (
                  <li key={notification.id} className={`rounded-lg px-3 py-2 text-xs ${notification.is_read ? "bg-white/[0.03]" : "bg-brand-500/10"}`}>
                    <p className="font-medium text-white">{notification.title}</p>
                    <p className="text-slate-400">{notification.message}</p>
                  </li>
                ))}
              </ul>
            )}
          </Card>
        </div>
      </div>

      <div className="grid gap-4 sm:grid-cols-3">
        {[
          { icon: MapPin, title: "Share a location", text: "Use GPS or a landmark so the right streetlight is matched." },
          { icon: Upload, title: "Add a photo", text: "Photos help technicians, but municipal verification is still required." },
          { icon: Radio, title: "Track in real time", text: "Status changes and assignments appear on your dashboard." },
        ].map((item) => (
          <Card key={item.title} className="flex gap-3">
            <item.icon className="mt-1 h-5 w-5 shrink-0 text-brand-300" />
            <div>
              <p className="font-medium text-white">{item.title}</p>
              <p className="text-sm text-slate-400">{item.text}</p>
            </div>
          </Card>
        ))}
      </div>

      {error ? <p className="text-sm text-rose-300">{error}</p> : null}
    </div>
  );
}