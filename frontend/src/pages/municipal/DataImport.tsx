import { useCallback, useEffect, useState } from "react";
import { Database, FileJson, RefreshCw, RotateCcw, ShieldCheck, Upload } from "lucide-react";
import { api, apiError } from "../../api/client";
import { Badge, Button, Card, CardTitle, Stat } from "../../components/ui";
import type { DatasetImport, DatasetSource } from "../../types";

const STATUS_TONES: Record<string, "slate" | "amber" | "green" | "red"> = {
  pending_confirmation: "amber",
  confirmed: "green",
  rolled_back: "slate",
  failed: "red",
};

export function DataImport() {
  const [sources, setSources] = useState<DatasetSource[]>([]);
  const [imports, setImports] = useState<DatasetImport[]>([]);
  const [preview, setPreview] = useState<DatasetImport | null>(null);
  const [sourceId, setSourceId] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [showSourceForm, setShowSourceForm] = useState(false);
  const [newSource, setNewSource] = useState({
    name: "",
    dataset_name: "",
    coverage: "",
    source_url: "",
    license: "",
    is_official: false,
    is_demo: true,
  });

  const load = useCallback(async () => {
    try {
      const [sourceResponse, importResponse] = await Promise.all([
        api.get("/admin/sources"),
        api.get("/admin/imports?limit=50"),
      ]);
      setSources(sourceResponse.data.items ?? []);
      setImports(importResponse.data.items ?? []);
      setSourceId((current) => current || (sourceResponse.data.items?.[0]?.id ?? ""));
    } catch (err) {
      setError(apiError(err));
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const runPreview = async (payload: FormData) => {
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const { data } = await api.post("/admin/imports/preview", payload);
      setPreview(data);
    } catch (err) {
      setError(apiError(err));
    } finally {
      setBusy(false);
    }
  };

  const previewDemo = async () => {
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const { data } = await api.post("/admin/imports/demo/preview");
      setPreview(data);
      setNotice("Demo preview loaded. Review the counts, then confirm to import the synthetic Pudukkottai sample.");
    } catch (err) {
      setError(apiError(err));
    } finally {
      setBusy(false);
    }
  };

  const previewFile = async () => {
    if (!sourceId) {
      setError("Select or create a dataset source first.");
      return;
    }
    if (!file) {
      setError("Choose a CSV, JSON or GeoJSON file.");
      return;
    }
    const form = new FormData();
    form.append("source_id", sourceId);
    form.append("file", file);
    await runPreview(form);
  };

  const confirm = async () => {
    if (!preview) return;
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      await api.post(`/admin/imports/${preview.id}/confirm`);
      setPreview(null);
      setNotice("Import confirmed. Assets were created or updated with provenance.");
      await load();
    } catch (err) {
      setError(apiError(err));
    } finally {
      setBusy(false);
    }
  };

  const rollback = async () => {
    if (!preview) return;
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      await api.post(`/admin/imports/${preview.id}/rollback`);
      setPreview(null);
      setNotice("Import rolled back. Assets created by the batch were removed and updated records restored.");
      await load();
    } catch (err) {
      setError(apiError(err));
    } finally {
      setBusy(false);
    }
  };

  const createSource = async (event: React.FormEvent) => {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const { data } = await api.post("/admin/sources", {
        name: newSource.name,
        dataset_name: newSource.dataset_name || newSource.name,
        coverage: newSource.coverage || null,
        source_url: newSource.source_url || null,
        license: newSource.license || null,
        is_official: newSource.is_official,
        is_demo: newSource.is_demo,
      });
      setSources((current) => [data, ...current]);
      setSourceId(data.id);
      setNewSource({ name: "", dataset_name: "", coverage: "", source_url: "", license: "", is_official: false, is_demo: true });
      setShowSourceForm(false);
      setNotice("Dataset source registered with provenance metadata.");
    } catch (err) {
      setError(apiError(err));
    } finally {
      setBusy(false);
    }
  };

  const pending = preview?.status === "pending_confirmation";
  const confirmed = preview?.status === "confirmed";

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="font-display text-3xl font-semibold text-white">Data import &amp; provenance</h1>
          <p className="mt-1 text-slate-400">
            Stage, review and confirm streetlight dataset batches. Every import stores its source and a rollback snapshot.
          </p>
        </div>
        <Button variant="secondary" onClick={() => void load()} disabled={busy}>
          <RefreshCw className="h-4 w-4" /> Refresh
        </Button>
      </div>

      {error ? <p className="text-sm text-rose-300">{error}</p> : null}
      {notice ? <p className="text-sm text-emerald-300">{notice}</p> : null}

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Stat label="Dataset sources" value={sources.length} hint="Provenance records" />
        <Stat label="Import batches" value={imports.length} hint="Preview to rolled back" />
        <Stat
          label="Pending review"
          value={imports.filter((item) => item.status === "pending_confirmation").length}
          hint="Awaiting confirmation"
          tone="text-amber-300"
        />
        <Stat label="Confirmed imports" value={imports.filter((item) => item.status === "confirmed").length} hint="Applied to assets" />
      </div>

      <div className="grid gap-4 lg:grid-cols-[1.1fr_1fr]">
        <Card>
          <CardTitle action={<Upload className="h-4 w-4 text-brand-300" />}>Import a file</CardTitle>
          <div className="space-y-3">
            <label className="block text-xs font-medium text-slate-400" htmlFor="source">
              Dataset source
            </label>
            <select
              id="source"
              value={sourceId}
              onChange={(event) => setSourceId(event.target.value)}
              className="w-full rounded-xl border border-white/10 bg-night-900 px-3 py-2 text-sm text-white focus:border-brand-500 focus:outline-none"
            >
              <option value="">Select a source…</option>
              {sources.map((source) => (
                <option key={source.id} value={source.id}>
                  {source.name} {source.is_demo ? "(demo)" : source.is_official ? "(official)" : ""}
                </option>
              ))}
            </select>

            <label className="flex cursor-pointer flex-col items-center justify-center gap-2 rounded-xl border border-dashed border-white/15 px-4 py-6 text-center text-sm text-slate-400">
              <FileJson className="h-6 w-6" />
              <span>{file ? file.name : "Choose a .csv, .json or .geojson file (max 5 MB)"}</span>
              <input
                type="file"
                accept=".csv,.json,.geojson"
                className="hidden"
                onChange={(event) => setFile(event.target.files?.[0] ?? null)}
              />
            </label>

            <div className="flex flex-wrap gap-2">
              <Button size="sm" onClick={() => void previewFile()} disabled={busy}>
                {busy ? "Working…" : "Preview file"}
              </Button>
              <Button size="sm" variant="secondary" onClick={() => void previewDemo()} disabled={busy}>
                <Database className="h-4 w-4" /> Load Pudukkottai demo
              </Button>
            </div>

            <details className="rounded-xl border border-white/10">
              <summary className="cursor-pointer px-3 py-2 text-sm text-slate-300">Register a dataset source</summary>
              <form onSubmit={createSource} className="space-y-2 px-3 pb-3">
                <input
                  value={newSource.name}
                  onChange={(event) => setNewSource((current) => ({ ...current, name: event.target.value }))}
                  placeholder="Source name"
                  required
                  className="w-full rounded-lg border border-white/10 bg-night-900 px-3 py-2 text-sm text-white"
                />
                <input
                  value={newSource.dataset_name}
                  onChange={(event) => setNewSource((current) => ({ ...current, dataset_name: event.target.value }))}
                  placeholder="Dataset name"
                  className="w-full rounded-lg border border-white/10 bg-night-900 px-3 py-2 text-sm text-white"
                />
                <input
                  value={newSource.coverage}
                  onChange={(event) => setNewSource((current) => ({ ...current, coverage: event.target.value }))}
                  placeholder="Coverage (e.g. Pudukkottai wards 1-8)"
                  className="w-full rounded-lg border border-white/10 bg-night-900 px-3 py-2 text-sm text-white"
                />
                <input
                  value={newSource.source_url}
                  onChange={(event) => setNewSource((current) => ({ ...current, source_url: event.target.value }))}
                  placeholder="Source URL"
                  className="w-full rounded-lg border border-white/10 bg-night-900 px-3 py-2 text-sm text-white"
                />
                <input
                  value={newSource.license}
                  onChange={(event) => setNewSource((current) => ({ ...current, license: event.target.value }))}
                  placeholder="License"
                  className="w-full rounded-lg border border-white/10 bg-night-900 px-3 py-2 text-sm text-white"
                />
                <label className="flex items-center gap-2 text-xs text-slate-300">
                  <input
                    type="checkbox"
                    checked={newSource.is_official}
                    onChange={(event) => setNewSource((current) => ({ ...current, is_official: event.target.checked }))}
                  />
                  Official government source
                </label>
                <label className="flex items-center gap-2 text-xs text-slate-300">
                  <input
                    type="checkbox"
                    checked={newSource.is_demo}
                    onChange={(event) => setNewSource((current) => ({ ...current, is_demo: event.target.checked }))}
                  />
                  Demo / synthetic data
                </label>
                <Button size="sm" type="submit" disabled={busy}>
                  Save source
                </Button>
              </form>
            </details>
          </div>
        </Card>

        <Card>
          <CardTitle action={<ShieldCheck className="h-4 w-4 text-brand-300" />}>Import batches</CardTitle>
          {imports.length === 0 ? (
            <p className="text-sm text-slate-400">No import batches yet.</p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="text-xs uppercase text-slate-500">
                  <tr>
                    <th className="py-2">Source / file</th>
                    <th className="py-2">Status</th>
                    <th className="py-2">Counts</th>
                    <th className="py-2">Date</th>
                  </tr>
                </thead>
                <tbody>
                  {imports.map((item) => (
                    <tr key={item.id} className="border-t border-white/5 align-top">
                      <td className="py-2">
                        <p className="font-medium text-white">{item.source_name ?? "Unknown source"}</p>
                        <p className="text-xs text-slate-400">{item.filename}</p>
                      </td>
                      <td className="py-2">
                        <Badge tone={STATUS_TONES[item.status] ?? "slate"}>{item.status}</Badge>
                      </td>
                      <td className="py-2 text-xs text-slate-300">
                        total {item.total_records} · valid {item.valid_count} · invalid {item.invalid_count} · dup{" "}
                        {item.duplicate_count} · imported {item.imported_count}
                      </td>
                      <td className="py-2 text-xs text-slate-400">{item.created_at?.slice(0, 19).replace("T", " ")}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Card>
      </div>

      {preview ? (
        <Card>
          <CardTitle
            action={
              <div className="flex gap-2">
                {pending ? (
                  <>
                    <Button size="sm" onClick={() => void confirm()} disabled={busy}>
                      Confirm import
                    </Button>
                    <Button size="sm" variant="secondary" onClick={() => setPreview(null)} disabled={busy}>
                      Dismiss
                    </Button>
                  </>
                ) : null}
                {confirmed ? (
                  <Button size="sm" variant="danger" onClick={() => void rollback()} disabled={busy}>
                    <RotateCcw className="h-4 w-4" /> Roll back
                  </Button>
                ) : null}
              </div>
            }
          >
            Preview · {preview.filename}
          </CardTitle>

          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
            <Stat label="Total" value={preview.total_records} />
            <Stat label="Valid" value={preview.valid_count} />
            <Stat label="Invalid" value={preview.invalid_count} tone="text-rose-300" />
            <Stat label="Duplicates" value={preview.duplicate_count} tone="text-amber-300" />
            <Stat label="Importable" value={preview.summary?.counts.importable ?? 0} tone="text-emerald-300" />
          </div>

          {preview.summary?.errors?.length ? (
            <div className="mt-4">
              <p className="mb-2 text-sm font-medium text-white">Review notes</p>
              <div className="overflow-x-auto">
                <table className="w-full text-left text-sm">
                  <thead className="text-xs uppercase text-slate-500">
                    <tr>
                      <th className="py-1">Line</th>
                      <th className="py-1">Record</th>
                      <th className="py-1">Kind</th>
                      <th className="py-1">Issues</th>
                    </tr>
                  </thead>
                  <tbody>
                    {preview.summary.errors.slice(0, 50).map((item, index) => (
                      <tr key={`${item.kind}-${item.line}-${index}`} className="border-t border-white/5">
                        <td className="py-1 text-slate-400">{item.line}</td>
                        <td className="py-1 text-slate-300">{item.record_id ?? "—"}</td>
                        <td className="py-1">
                          <Badge tone={item.kind === "duplicate" ? "amber" : "red"}>{item.kind}</Badge>
                        </td>
                        <td className="py-1 text-slate-300">{item.errors.join(" ")}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          ) : null}

          {preview.summary?.samples?.length ? (
            <div className="mt-4">
              <p className="mb-2 text-sm font-medium text-white">Sample records</p>
              <div className="overflow-x-auto">
                <table className="w-full text-left text-sm">
                  <thead className="text-xs uppercase text-slate-500">
                    <tr>
                      <th className="py-1">Record</th>
                      <th className="py-1">Location</th>
                      <th className="py-1">Ward</th>
                      <th className="py-1">Status</th>
                      <th className="py-1">Coordinates</th>
                      <th className="py-1">Action</th>
                    </tr>
                  </thead>
                  <tbody>
                    {preview.summary.samples.map((sample, index) => (
                      <tr key={`${sample.record_id}-${index}`} className="border-t border-white/5">
                        <td className="py-1 font-mono text-xs text-slate-300">{String(sample.record_id ?? "—")}</td>
                        <td className="py-1 text-slate-300">{String(sample.location_name ?? "—")}</td>
                        <td className="py-1 text-slate-300">{String(sample.ward ?? "—")}</td>
                        <td className="py-1 text-slate-300">{String(sample.status ?? "—")}</td>
                        <td className="py-1 text-xs text-slate-400">
                          {sample.latitude != null && sample.longitude != null
                            ? `${Number(sample.latitude).toFixed(5)}, ${Number(sample.longitude).toFixed(5)}`
                            : "—"}
                        </td>
                        <td className="py-1 text-xs text-slate-400">{String(sample.action ?? "—")}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          ) : null}

          {confirmed ? (
            <p className="mt-4 text-xs text-slate-400">
              Confirmed at {preview.completed_at?.replace("T", " ")}. Rollback restores the pre-import snapshot and removes
              records created by this batch.
            </p>
          ) : null}
        </Card>
      ) : null}
    </div>
  );
}