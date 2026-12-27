export interface BarDatum {
  name: string;
  count: number;
}

export function BarList({ data, color = "#3b82f6", emptyText = "No data yet." }: { data: BarDatum[]; color?: string; emptyText?: string }) {
  const max = Math.max(1, ...data.map((entry) => entry.count));
  if (data.length === 0) return <p className="text-sm text-slate-400">{emptyText}</p>;
  return (
    <ul className="space-y-2">
      {data.map((entry) => (
        <li key={entry.name}>
          <div className="mb-1 flex items-center justify-between text-xs">
            <span className="text-slate-300">{entry.name}</span>
            <span className="font-mono text-slate-400">{entry.count}</span>
          </div>
          <div className="h-2 w-full overflow-hidden rounded-full bg-white/10">
            <div
              className="h-full rounded-full"
              style={{ width: `${Math.max(4, (entry.count / max) * 100)}%`, backgroundColor: color }}
            />
          </div>
        </li>
      ))}
    </ul>
  );
}

export function TrendLine({ data, color = "#38bdf8" }: { data: { day: string; count: number }[]; color?: string }) {
  if (data.length === 0) return <p className="text-sm text-slate-400">No reports yet.</p>;
  const max = Math.max(1, ...data.map((entry) => entry.count));
  const width = 100 / data.length;
  return (
    <div className="flex h-32 items-end gap-1">
      {data.map((entry, index) => (
        <div key={`${entry.day}-${index}`} className="flex flex-1 flex-col items-center gap-1">
          <div className="flex h-24 w-full items-end">
            <div
              className="w-full rounded-t"
              style={{ height: `${Math.max(4, (entry.count / max) * 100)}%`, backgroundColor: color }}
              title={`${entry.day}: ${entry.count}`}
            />
          </div>
          {index % Math.max(1, Math.floor(data.length / 6)) === 0 ? (
            <span className="truncate text-[10px] text-slate-500">{entry.day.slice(5)}</span>
          ) : null}
        </div>
      ))}
    </div>
  );
}