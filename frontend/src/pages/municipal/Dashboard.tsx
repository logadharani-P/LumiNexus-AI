import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  Activity,
  AlertTriangle,
  RefreshCw,
  RotateCcw,
  ShieldCheck,
  Users,
} from "lucide-react";
import { api, apiError } from "../../api/client";
import { useAuth } from "../../auth/AuthContext";
import { MapView } from "../../components/MapView";
import { BarList, TrendLine } from "../../components/Charts";
import { Badge, Button, Card, CardTitle, Stat } from "../../components/ui";
import type { Analytics, Provenance, Streetlight } from "../../types";

const STATUS_OPTIONS = [
  "working",
  "faulty",
  "maintenance",
  "maintenance_in_progress",
  "repair_pending_verification",
  "verified_working",
  "unverified",
  "inactive",
];

export function MunicipalDashboard() {
  const { user } = useAuth();
  const [analytics, setAnalytics] = useState<Analytics | null>(null);
  const [streetlights, setStreetlights] = useState<Streetlight[]>([]);
  const [selected, setSelected] = useState<Streetlight | null>(null);
  const [provenance, setProvenance] = useState<Provenance | null>(null);
  const [provenanceLoading, setProvenanceLoading] = useState(false);
  const [status, setStatus] = useState("working");
  const [notes, setNotes] = useState("");
  const [verifyNotes, setVerifyNotes] = useState("");
  const [saving, setSaving] = useState(false);
  const [verifying, setVerifying] = useState(false);
  const [municipality, setMunicipality] = useState("");
  const [dataQuality, setDataQuality] = useState("");
  const [verification, setVerification] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const params = new URLSearchParams();
      if (municipality) params.set("municipality", municipality);
      if (dataQuality) params.set("data_quality_status", dataQuality);
      if (verification) params.set("verification_status", verification);
      const query = params.toString();
      const [analyticsResponse, lightsResponse] = await Promise.all([
        api.get("/municipal/analytics"),
        api.get(`/municipal/streetlights${query ? `?${query}` : ""}`),
      ]);
      setAnalytics(analyticsResponse.data);
      const lights: Streetlight[] = lightsResponse.data.items ?? [];
      setStreetlights(lights);
      setSelected((current) =>
        current && lights.some((light) => light.id === current.id) ? current : lights[0] ?? null,
      );
    } catch (err) {
      setError(apiError(err));
    } finally {
      setLoading(false);
    }
  }, [municipality, dataQuality, verification]);

  const loadProvenance = useCallback(async (id: string) => {
    setProvenanceLoading(true);
    try {
      const { data } = await api.get(`/municipal/streetlights/${id}/provenance`);
      setProvenance(data);
    } catch {
      setProvenance(null);
    } finally {
      setProvenanceLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  useEffect(() => {
    if (selected) setStatus(selected.status);
  }, [selected?.id]);

  useEffect(() => {
    if (!selected) {
      setProvenance(null);
      return;
    }
    void loadProvenance(selected.id);
  }, [selected?.id, loadProvenance]);

  const updateStatus = async (event: React.FormEvent) => {
    event.preventDefault();
    if (!selected) return;
    setSaving(true);
    setError(null);
    try {
      const { data } = await api.patch(`/municipal/streetlights/${selected.id}`, { status, notes });
      setSelected(data);
      setStatus(data.status);
      await load();
      await loadProvenance(selected.id);
    } catch (err) {
      setError(apiError(err));
    } finally {
      setSaving(false);
    }
  };

  const verifyAsset = async (approve: boolean) => {
    if (!selected) return;
    setVerifying(true);
    setError(null);
    try {
      await api.post(`/municipal/streetlights/${selected.id}/verify`, {
        approve,
        notes: verifyNotes || undefined,
      });
      setVerifyNotes("");
      await load();
      await loadProvenance(selected.id);
    } catch (err) {
      setError(apiError(err));
    } finally {
      setVerifying(false);
    }
  };

  const resetFilters = () => {
    setMunicipality("");
    setDataQuality("");
    setVerification("");
  };

  const municipalities = Array.from(new Set(streetlights.map((light) => light.municipality).filter(Boolean))) as string[];
  const overview = analytics?.overview;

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
          <h1 className="font-display text-3xl font-semibold text-white">Municipal command center</h1>
          <p className="mt-1 text-slate-400">Operational health, verification queue and streetlight intelligence.</p>
        </div>
        <Button variant="secondary" onClick={() => void load()}>
          <RefreshCw className="h-4 w-4" /> Refresh
        </Button>
      </div>

      {error ? <p className="text-sm text-rose-300">{error}</p> : null}

      <div className="flex flex-wrap items-end gap-3">
        <div>
          <label className="mb-1 block text-xs font-medium text-slate-400" htmlFor="filter-municipality">
            Municipality
          </label>
          <select
            id="filter-municipality"
            value={municipality}
            onChange={(event) => setMunicipality(event.target.value)}
            className="rounded-xl border border-white/10 bg-night-900 px-3 py-2 text-sm text-white focus:border-brand-500 focus:outline-none"
          >
            <option value="">All</option>
            {municipalities.map((item) => (
              <option key={item} value={item}>
                {item}
              </option>
            ))}
          </select>
        </div>
        <div>
          <label className="mb-1 block text-xs font-medium text-slate-400" htmlFor="filter-quality">
            Data quality
          </label>
          <select
            id="filter-quality"
            value={dataQuality}
            onChange={(event) => setDataQuality(event.target.value)}
            className="rounded-xl border border-white/10 bg-night-900 px-3 py-2 text-sm text-white focus:border-brand-500 focus:outline-none"
          >
            <option value="">All</option>
            <option value="imported_demo">Imported demo</option>
            <option value="imported_official">Imported official</option>
            <option value="verified">Verified</option>
            <option value="verification_rejected">Verification rejected</option>
            <option value="legacy_demonstration">Legacy demo</option>
          </select>
        </div>
        <div>
          <label className="mb-1 block text-xs font-medium text-slate-400" htmlFor="filter-verification">
            Verification
          </label>
          <select
            id="filter-verification"
            value={verification}
            onChange={(event) => setVerification(event.target.value)}
            className="rounded-xl border border-white/10 bg-night-900 px-3 py-2 text-sm text-white focus:border-brand-500 focus:outline-none"
          >
            <option value="">All</option>
            <option value="pending">Pending</option>
            <option value="approved">Approved</option>
            <option value="rejected">Rejected</option>
          </select>
        </div>
        <Button variant="ghost" size="sm" onClick={resetFilters}>
          Reset filters
        </Button>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Stat label="Streetlights" value={overview?.total_streetlights ?? 0} hint={`${overview?.working ?? 0} working`} />
        <Stat label="Faulty / maintenance" value={`${overview?.faulty ?? 0} / ${overview?.maintenance ?? 0}`} hint="Needs attention" tone="text-amber-300" />
        <Stat label="Pending complaints" value={overview?.pending_complaints ?? 0} hint="Open or verifying" tone="text-violet-300" />
        <Stat label="Verified tasks" value={overview?.verified_tasks ?? 0} hint={`${overview?.total_employees ?? 0} employees`} />
      </div>

      <div className="grid gap-4 lg:grid-cols-3">
        <Card>
          <CardTitle>Fault reports over time</CardTitle>
          <TrendLine data={analytics?.fault_reports_over_time ?? []} />
        </Card>
        <Card>
          <CardTitle>Streetlight status</CardTitle>
          <BarList data={analytics?.streetlight_status ?? []} color="#10b981" />
        </Card>
        <Card>
          <CardTitle>Task status mix</CardTitle>
          <BarList data={analytics?.pending_maintenance ?? []} color="#f59e0b" />
        </Card>
      </div>

      <div className="grid gap-4 lg:grid-cols-3">
        <Card>
          <CardTitle>Fault categories</CardTitle>
          <BarList data={analytics?.fault_categories ?? []} color="#a855f7" />
        </Card>
        <Card>
          <CardTitle>Employee workload</CardTitle>
          <BarList data={analytics?.employee_task_distribution ?? []} color="#38bdf8" />
        </Card>
        <Card>
          <CardTitle>Complaint priorities</CardTitle>
          <BarList data={analytics?.complaint_priorities ?? []} color="#fbbf24" />
        </Card>
      </div>

      <div className="grid gap-4 lg:grid-cols-[1.4fr_1fr]">
        <Card className="p-0">
          <div className="flex items-center justify-between border-b border-white/10 px-5 py-4">
            <CardTitle>Streetlight map</CardTitle>
            <Badge tone="slate">{streetlights.length} registered</Badge>
          </div>
          <MapView streetlights={streetlights} height="420px" selectedId={selected?.id} onSelect={setSelected} />
        </Card>

        <div className="space-y-4">
          <Card>
            <CardTitle action={<ShieldCheck className="h-4 w-4 text-brand-300" />}>Selected streetlight</CardTitle>
            {selected ? (
              <form onSubmit={updateStatus} className="space-y-3">
                <div>
                  <p className="font-mono text-lg font-semibold text-white">{selected.code}</p>
                  <p className="text-sm text-slate-300">{selected.location_name}</p>
                  <p className="text-xs text-slate-500">
                    Ward {selected.ward} · {selected.category} · installed {selected.installed_year ?? "—"}
                    {selected.installation_date ? ` · ${selected.installation_date}` : ""}
                  </p>
                  <div className="mt-2 flex flex-wrap gap-1.5">
                    <Badge tone={selected.status === "working" ? "green" : selected.status === "faulty" ? "red" : "amber"}>
                      {selected.status}
                    </Badge>
                    <Badge tone={selected.verification_status === "approved" ? "green" : "slate"}>
                      {selected.verification_status ?? "pending"}
                    </Badge>
                    <Badge tone="slate">{selected.open_complaints} open complaints</Badge>
                    {selected.is_demo ? <Badge tone="amber">demo</Badge> : null}
                  </div>
                </div>
                <div className="grid gap-2 sm:grid-cols-2">
                  <div>
                    <label className="mb-1 block text-xs font-medium text-slate-400" htmlFor="status">
                      Status
                    </label>
                    <select
                      id="status"
                      value={status}
                      onChange={(event) => setStatus(event.target.value)}
                      className="w-full rounded-xl border border-white/10 bg-night-900 px-3 py-2 text-sm text-white focus:border-brand-500 focus:outline-none"
                    >
                      {STATUS_OPTIONS.map((option) => (
                        <option key={option} value={option}>
                          {option}
                        </option>
                      ))}
                    </select>
                  </div>
                  <div>
                    <label className="mb-1 block text-xs font-medium text-slate-400" htmlFor="notes">
                      Notes
                    </label>
                    <input
                      id="notes"
                      value={notes}
                      onChange={(event) => setNotes(event.target.value)}
                      placeholder="Optional note"
                      className="w-full rounded-xl border border-white/10 bg-night-900 px-3 py-2 text-sm text-white focus:border-brand-500 focus:outline-none"
                    />
                  </div>
                </div>
                <Button size="sm" type="submit" disabled={saving}>
                  {saving ? <Spinner /> : "Update status"}
                </Button>
              </form>
            ) : (
              <p className="text-sm text-slate-400">Select a streetlight on the map.</p>
            )}
          </Card>

          {selected ? (
            <Card>
              <CardTitle action={<RotateCcw className="h-4 w-4 text-brand-300" />}>Provenance &amp; verification</CardTitle>
              {provenanceLoading ? (
                <p className="text-sm text-slate-400">Loading provenance…</p>
              ) : provenance ? (
                <div className="space-y-3">
                  <div className="grid gap-2 text-sm sm:grid-cols-2">
                    <div>
                      <p className="text-xs text-slate-500">Official asset id</p>
                      <p className="font-mono text-xs text-white">{provenance.streetlight.official_asset_id ?? "—"}</p>
                    </div>
                    <div>
                      <p className="text-xs text-slate-500">Source record</p>
                      <p className="font-mono text-xs text-white">{provenance.streetlight.source_record_id ?? "—"}</p>
                    </div>
                    <div>
                      <p className="text-xs text-slate-500">Dataset</p>
                      <p className="text-xs text-white">{provenance.source?.dataset_name ?? provenance.source?.name ?? "Legacy / manual record"}</p>
                    </div>
                    <div>
                      <p className="text-xs text-slate-500">Last verified</p>
                      <p className="text-xs text-white">{provenance.streetlight.last_verified_at ?? "—"}</p>
                    </div>
                  </div>

                  <div className="flex flex-wrap gap-2">
                    <Button size="sm" onClick={() => void verifyAsset(true)} disabled={verifying}>
                      Verify asset
                    </Button>
                    <Button
                      size="sm"
                      variant="secondary"
                      onClick={() => void verifyAsset(false)}
                      disabled={verifying}
                    >
                      Reject verification
                    </Button>
                  </div>
                  <input
                    value={verifyNotes}
                    onChange={(event) => setVerifyNotes(event.target.value)}
                    placeholder="Verification note (optional)"
                    className="w-full rounded-xl border border-white/10 bg-night-900 px-3 py-2 text-sm text-white focus:border-brand-500 focus:outline-none"
                  />

                  {provenance.verifications.length ? (
                    <div>
                      <p className="mb-1 text-xs font-medium text-slate-400">Verification records</p>
                      <div className="space-y-1">
                        {provenance.verifications.slice(0, 5).map((item) => (
                          <div key={item.id} className="rounded-lg bg-white/5 px-2 py-1 text-xs text-slate-300">
                            <span className="font-medium text-white">{item.status}</span> · {item.verified_by_name ?? "Officer"}{" "}
                            · {item.notes ?? "No note"}
                          </div>
                        ))}
                      </div>
                    </div>
                  ) : null}

                  {provenance.status_history.length ? (
                    <div>
                      <p className="mb-1 text-xs font-medium text-slate-400">Status history</p>
                      <div className="max-h-40 space-y-1 overflow-auto">
                        {provenance.status_history.slice(0, 10).map((item) => (
                          <div key={item.id} className="rounded-lg bg-white/5 px-2 py-1 text-xs text-slate-300">
                            <span className="font-mono">
                              {item.old_status ?? "—"} → {item.new_status ?? "—"}
                            </span>{" "}
                            · {item.source} · {item.actor_name ?? "system"} · {item.created_at?.slice(0, 19).replace("T", " ")}
                            {item.reason ? <span className="block text-slate-400">{item.reason}</span> : null}
                          </div>
                        ))}
                      </div>
                    </div>
                  ) : null}

                  {provenance.imports.length ? (
                    <div>
                      <p className="mb-1 text-xs font-medium text-slate-400">Import batches</p>
                      <div className="space-y-1">
                        {provenance.imports.slice(0, 5).map((item) => (
                          <div key={item.id} className="rounded-lg bg-white/5 px-2 py-1 text-xs text-slate-300">
                            {item.filename} · {item.status} · imported {item.imported_count}
                          </div>
                        ))}
                      </div>
                    </div>
                  ) : null}
                </div>
              ) : (
                <p className="text-sm text-slate-400">No provenance record for this asset.</p>
              )}
            </Card>
          ) : null}

          <Card>
            <CardTitle>Quick actions</CardTitle>
            <div className="grid gap-2 sm:grid-cols-2">
              <Link to="/municipal/complaints" className="rounded-xl border border-white/10 p-3 text-sm hover:border-brand-400/40">
                <AlertTriangle className="mb-1 h-4 w-4 text-amber-300" />
                Complaint queue
              </Link>
              <Link to="/municipal/tasks" className="rounded-xl border border-white/10 p-3 text-sm hover:border-brand-400/40">
                <ShieldCheck className="mb-1 h-4 w-4 text-brand-300" />
                Verification queue
              </Link>
              <Link to="/municipal/employees" className="rounded-xl border border-white/10 p-3 text-sm hover:border-brand-400/40">
                <Users className="mb-1 h-4 w-4 text-cyan-300" />
                Employees
              </Link>
              {user?.is_admin ? (
                <Link to="/municipal/data-import" className="rounded-xl border border-white/10 p-3 text-sm hover:border-brand-400/40">
                  <ShieldCheck className="mb-1 h-4 w-4 text-emerald-300" />
                  Data import
                </Link>
              ) : null}
              <Link to="/municipal/audit" className="rounded-xl border border-white/10 p-3 text-sm hover:border-brand-400/40">
                <Activity className="mb-1 h-4 w-4 text-violet-300" />
                Audit log
              </Link>
            </div>
          </Card>
        </div>
      </div>
    </div>
  );
}

function Spinner({ className = "h-4 w-4" }: { className?: string }) {
  return <span className={`inline-block animate-spin rounded-full border-2 border-current border-t-transparent ${className}`} />;
}