"use client";
import { useCallback, useEffect, useMemo, useState } from "react";
import { api, API, EVENT_ICON, pretty, SEV_COLOR, type AlertRow } from "@/lib/api";
import { Btn, Panel, Sev } from "./ui";

export default function AlertsTab({ active }: { active: boolean }) {
  const [rows, setRows] = useState<AlertRow[]>([]);
  const [stats, setStats] = useState({ total: 0, real: 0, false: 0 });
  const [filter, setFilter] = useState("ALL");
  const [open, setOpen] = useState<AlertRow | null>(null);

  const load = useCallback(async () => {
    const d = await api.alerts();
    setRows(d.rows);
    setStats({ total: d.total, real: d.real, false: d.false });
  }, []);
  useEffect(() => {                       // refresh while the tab is visible
    if (!active) return;
    load();
    const id = setInterval(load, 5000);
    return () => clearInterval(id);
  }, [load, active]);

  const verify = async (r: AlertRow, v: "" | "REAL" | "FALSE") => {
    const next = r.verified === v ? "" : v;
    setRows((rs) => rs.map((x) => (x.id === r.id ? { ...x, verified: next } : x)));
    await api.verify(r.id, next);
    load();
  };

  const types = useMemo(() => ["ALL", ...Array.from(new Set(rows.map((r) => r.event)))], [rows]);
  const shown = filter === "ALL" ? rows : rows.filter((r) => r.event === filter);
  const precision = stats.real + stats.false ? Math.round((100 * stats.real) / (stats.real + stats.false)) : null;

  return (
    <div className="space-y-5">
      <div className="grid grid-cols-2 gap-4 md:grid-cols-4" data-ui>
        {[
          [String(stats.total), "Total alerts"],
          [String(stats.real), "Verified real"],
          [String(stats.false), "False alarms"],
          [precision === null ? "—" : `${precision}%`, "Precision (verified)"],
        ].map(([v, l]) => (
          <div key={l} className="glass glass-hover p-5"><div className="font-mono text-2xl text-white">{v}</div><div className="micro mt-2">{l}</div></div>
        ))}
      </div>

      <Panel title="// Alert log" right={<Btn onClick={load}>↻ Refresh</Btn>}>
        <p className="mb-4 text-[12px] text-slate-400">Mark every alert REAL or FALSE after checking it - this gives the real-world precision of the system for the report.</p>
        <div className="mb-4 flex flex-wrap gap-1.5">
          {types.map((t) => (
            <button key={t} onClick={() => setFilter(t)}
                    className={`rounded-full border px-3 py-1 font-mono text-[10.5px] uppercase tracking-wider transition ${
                      filter === t ? "border-cyan/60 bg-cyan/15 text-cyan" : "border-white/10 text-slate-400 hover:text-slate-100"}`}>
              {t === "ALL" ? "All" : `${EVENT_ICON[t] ?? ""} ${pretty(t)}`}
            </button>
          ))}
        </div>
        <div className="overflow-x-auto">
          <table className="w-full min-w-[860px] border-separate border-spacing-y-1.5 text-left">
            <thead>
              <tr className="micro">
                <th className="px-3 py-1 font-normal">Snapshot</th><th className="px-3 py-1 font-normal">Time</th>
                <th className="px-3 py-1 font-normal">Type</th><th className="px-3 py-1 font-normal">Detail</th>
                <th className="px-3 py-1 font-normal">Source</th><th className="px-3 py-1 font-normal">Verified</th>
              </tr>
            </thead>
            <tbody>
              {shown.length === 0 && <tr><td colSpan={6} className="px-3 py-6 font-mono text-[12px] text-slate-500">No alerts.</td></tr>}
              {shown.map((r) => (
                <tr key={r.id} className="bg-black/40 text-[12px]">
                  <td className="rounded-l-xl px-3 py-2" style={{ borderLeft: `2px solid ${SEV_COLOR[r.severity] ?? "#94a3b8"}` }}>
                    {r.snapshot
                      // eslint-disable-next-line @next/next/no-img-element
                      ? <button onClick={() => setOpen(r)}><img src={`${API}${r.snapshot}`} alt="" className="h-12 w-20 rounded-md object-cover ring-1 ring-white/10 transition hover:ring-cyan/60" /></button>
                      : <span className="micro">—</span>}
                  </td>
                  <td className="whitespace-nowrap px-3 py-2 font-mono text-slate-300">{r.timestamp}</td>
                  <td className="whitespace-nowrap px-3 py-2"><span className="font-semibold text-white">{EVENT_ICON[r.event] ?? "⚠️"} {pretty(r.event)}</span><div className="mt-1"><Sev severity={r.severity} /></div></td>
                  <td className="max-w-md px-3 py-2 text-slate-400">{r.detail}</td>
                  <td className="px-3 py-2 font-mono text-[11px] text-slate-500">{r.source}</td>
                  <td className="rounded-r-xl px-3 py-2">
                    <div className="flex gap-1">
                      {(["REAL", "FALSE"] as const).map((v) => (
                        <button key={v} onClick={() => verify(r, v)}
                                className={`rounded-full border px-2.5 py-1 font-mono text-[10px] tracking-wider transition ${
                                  r.verified === v
                                    ? v === "REAL" ? "border-acid/60 bg-acid/15 text-acid" : "border-alert/60 bg-alert/15 text-alert"
                                    : "border-white/10 text-slate-500 hover:text-slate-200"}`}>
                          {v}
                        </button>
                      ))}
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Panel>

      {open && (
        <div className="fixed inset-0 z-50 grid place-items-center bg-black/80 p-6 backdrop-blur" onClick={() => setOpen(null)} data-ui>
          <figure className="glass brackets max-w-4xl p-3" onClick={(e) => e.stopPropagation()}>
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src={`${API}${open.snapshot}`} alt={`${open.event} snapshot`} className="max-h-[75vh] rounded-lg" />
            <figcaption className="mt-3 flex items-center justify-between px-1">
              <span className="font-display text-lg font-semibold text-white">{EVENT_ICON[open.event] ?? "⚠️"} {pretty(open.event)} · <span className="font-mono text-sm text-slate-400">{open.timestamp}</span></span>
              <Btn onClick={() => setOpen(null)}>Close ✕</Btn>
            </figcaption>
          </figure>
        </div>
      )}
    </div>
  );
}
