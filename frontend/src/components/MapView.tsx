import { useEffect, useMemo, useRef, useState } from "react";
import L from "leaflet";
import { MapContainer, Marker, Popup, TileLayer, useMap } from "react-leaflet";
import type { LatLngExpression } from "leaflet";
import "leaflet/dist/leaflet.css";
import type { Streetlight } from "../types";

const COLORS: Record<string, string> = {
  working: "#10b981",
  faulty: "#ef4444",
  maintenance: "#f59e0b",
  unverified: "#64748b",
  inactive: "#94a3b8",
  maintenance_in_progress: "#0ea5e9",
  repair_pending_verification: "#8b5cf6",
  verified_working: "#0d9488",
};

function iconFor(status: string) {
  const color = COLORS[status] ?? COLORS.slate;
  return L.divIcon({
    className: "luminexus-marker",
    html: `<span style="display:block;width:14px;height:14px;border-radius:9999px;background:${color};border:2px solid #0b1220;box-shadow:0 0 10px ${color}"></span>`,
    iconSize: [14, 14],
    iconAnchor: [7, 7],
  });
}

function clusterIcon(count: number) {
  return L.divIcon({
    className: "luminexus-cluster",
    html: `<span style="display:flex;align-items:center;justify-content:center;width:34px;height:34px;border-radius:9999px;background:rgba(15,23,42,0.9);border:2px solid #38bdf8;color:#fff;font-size:12px;font-weight:700">${count}</span>`,
    iconSize: [34, 34],
    iconAnchor: [17, 17],
  });
}

function FitBounds({ points }: { points: LatLngExpression[] }) {
  const map = useMap();
  const fitted = useRef(false);
  useEffect(() => {
    if (fitted.current) return;
    if (points.length > 1) map.fitBounds(points as [number, number][], { padding: [40, 40] });
    else if (points.length === 1) map.setView(points[0], 14);
    fitted.current = true;
  }, [map, points]);
  return null;
}

function ClusterZoom({ bounds, onExpand }: { bounds: LatLngExpression[]; onExpand: () => void }) {
  const map = useMap();
  return (
    <button
      type="button"
      className="mt-1 rounded-lg bg-brand-600 px-2 py-1 text-xs font-semibold text-white"
      onClick={() => {
        map.closePopup();
        onExpand();
        map.fitBounds(bounds as [number, number][], { padding: [30, 30] });
      }}
    >
      Zoom to area
    </button>
  );
}

interface ClusterProps {
  position: [number, number];
  count: number;
  bounds: LatLngExpression[];
  members: Streetlight[];
  onExpand: () => void;
}

function ClusterMarker({ position, count, bounds, members, onExpand }: ClusterProps) {
  return (
    <Marker position={position} icon={clusterIcon(count)}>
      <Popup>
        <div className="min-w-[210px] space-y-1 text-sm">
          <p className="font-semibold text-slate-900">{count} streetlights clustered</p>
          <p className="text-xs text-slate-600">
            {members.slice(0, 8).map((member) => member.code).join(", ")}
            {members.length > 8 ? "…" : ""}
          </p>
          <ClusterZoom bounds={bounds} onExpand={onExpand} />
        </div>
      </Popup>
    </Marker>
  );
}

interface MapViewProps {
  streetlights: Streetlight[];
  height?: string;
  selectedId?: string;
  onSelect?: (streetlight: Streetlight) => void;
  onClick?: (latitude: number, longitude: number) => void;
}

export function MapView({ streetlights, height = "420px", selectedId, onSelect, onClick }: MapViewProps) {
  const [expandedKey, setExpandedKey] = useState<string | null>(null);
  const points = useMemo<LatLngExpression[]>(
    () => streetlights.map((item) => [item.latitude, item.longitude] as LatLngExpression),
    [streetlights],
  );

  const clusters = useMemo(() => {
    const cell = 0.02;
    const groups = new Map<string, Streetlight[]>();
    for (const item of streetlights) {
      if (item.latitude == null || item.longitude == null) continue;
      const key = `${Math.round(item.latitude / cell)}_${Math.round(item.longitude / cell)}`;
      const group = groups.get(key) ?? [];
      group.push(item);
      groups.set(key, group);
    }
    return Array.from(groups.entries())
      .filter(([key, group]) => group.length > 1 && key !== expandedKey)
      .map(([key, group]) => {
        if (group.length <= 1) return null;
        const lats = group.map((item) => item.latitude as number);
        const lngs = group.map((item) => item.longitude as number);
        return {
          key,
          members: group,
          position: [(Math.min(...lats) + Math.max(...lats)) / 2, (Math.min(...lngs) + Math.max(...lngs)) / 2] as [number, number],
          bounds: group.map((item) => [item.latitude, item.longitude] as [number, number]),
        };
      })
      .filter((cluster): cluster is NonNullable<typeof cluster> => cluster !== null);
  }, [streetlights, expandedKey]);

  const clusteredIds = new Set(clusters.flatMap((cluster) => cluster.members.map((member) => member.id)));
  const singles = streetlights.filter((item) => item.latitude != null && item.longitude != null && !clusteredIds.has(item.id));

  return (
    <div className="overflow-hidden rounded-2xl border border-white/10" style={{ height }}>
      <MapContainer center={[10.3819, 78.2167]} zoom={13} scrollWheelZoom style={{ height: "100%", width: "100%" }}>
        <TileLayer attribution='&copy; OpenStreetMap contributors' url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png" />
        <FitBounds points={points} />
        {clusters.map((cluster, index) => (
          <ClusterMarker
            key={`cluster-${index}`}
            position={cluster.position}
            count={cluster.members.length}
            bounds={cluster.bounds}
            members={cluster.members}
            onExpand={() => setExpandedKey(cluster.key)}
          />
        ))}
        {singles.map((streetlight) => (
          <Marker
            key={streetlight.id}
            position={[streetlight.latitude as number, streetlight.longitude as number]}
            icon={iconFor(streetlight.status)}
            eventHandlers={
              onClick
                ? {
                    click: () => onClick(streetlight.latitude as number, streetlight.longitude as number),
                  }
                : undefined
            }
          >
            <Popup>
              <div className="min-w-[220px] space-y-1 text-sm">
                <p className="font-semibold text-slate-900">
                  {streetlight.code} · {streetlight.location_name}
                </p>
                <p className="text-xs text-slate-600">
                  Ward {streetlight.ward} · {streetlight.category}
                  {streetlight.municipality ? ` · ${streetlight.municipality}` : ""}
                </p>
                <p className="text-xs text-slate-600">Status: {streetlight.status}</p>
                <p className="text-xs text-slate-600">
                  Data: {streetlight.data_quality_status ?? "unverified"} · Verification:{" "}
                  {streetlight.verification_status ?? "pending"}
                </p>
                {streetlight.official_asset_id ? (
                  <p className="text-xs text-slate-600">Official asset: {streetlight.official_asset_id}</p>
                ) : null}
                {streetlight.is_demo ? <p className="text-xs font-medium text-amber-700">Demo data</p> : null}
                <p className="text-xs text-slate-600">Open complaints: {streetlight.open_complaints}</p>
                {onSelect ? (
                  <button
                    type="button"
                    className="mt-1 rounded-lg bg-brand-600 px-2 py-1 text-xs font-semibold text-white"
                    onClick={() => onSelect(streetlight)}
                  >
                    {selectedId === streetlight.id ? "Selected" : "View details"}
                  </button>
                ) : null}
              </div>
            </Popup>
          </Marker>
        ))}
      </MapContainer>
    </div>
  );
}