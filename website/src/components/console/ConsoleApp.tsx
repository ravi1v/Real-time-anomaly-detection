"use client";
// Operator console: live monitoring, video analysis, alert log and settings - same HUD design
// as the landing page, driven by the Python API (server.py).
import { useEffect, useState } from "react";
import Link from "next/link";
import { api } from "@/lib/api";
import { blip, getBands, startAmbient, stopAmbient, unlockAudio, getLevel } from "@/lib/audio";
import { setState, useStore } from "@/lib/store";
import LiveTab from "./LiveTab";
import AnalyseTab from "./AnalyseTab";
import AlertsTab from "./AlertsTab";
import SettingsTab from "./SettingsTab";

const TABS = [
  { id: "live", label: "Live monitor" },
  { id: "analyse", label: "Analyse video" },
  { id: "alerts", label: "Alert log" },
  { id: "settings", label: "Settings" },
] as const;
type Tab = (typeof TABS)[number]["id"];

function useClock() {
  const [t, setT] = useState("--:--:--");
  useEffect(() => { const id = setInterval(() => setT(new Date().toLocaleTimeString("en-GB")), 1000); return () => clearInterval(id); }, []);
  return t;
}

function AudioToggle() {
  const sound = useStore((s) => s.sound);
  const [bars, setBars] = useState([3, 3, 3, 3, 3]);
  useEffect(() => {
    let id = 0;
    const root = document.documentElement;
    const tick = () => {
      const b = getBands();
      setBars([2, 3, 4, 5, 6].map((i) => 3 + Math.round(b[i] * 14)));
      root.style.setProperty("--level", getLevel().toFixed(3));
      id = requestAnimationFrame(tick);
    };
    id = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(id);
  }, []);
  return (
    <button aria-pressed={sound} aria-label="Toggle interface sound"
            onClick={() => { unlockAudio(); if (sound) stopAmbient(); else startAmbient(); setState({ sound: !sound }); setTimeout(() => blip("select"), 30); }}
            className="flex h-9 items-center gap-[3px] rounded-full border border-white/10 px-3 transition hover:border-cyan/50"
            title="Alert sounds + ambient">
      {bars.map((h, i) => (
        <span key={i} className={`w-[2px] rounded-full ${sound ? "bg-cyan shadow-[0_0_6px_#22d3ee]" : "bg-slate-600"}`} style={{ height: h }} />
      ))}
      <span className="micro ml-1.5 hidden lg:inline">{sound ? "AUDIO ON" : "AUDIO"}</span>
    </button>
  );
}

export default function ConsoleApp() {
  const [tab, setTab] = useState<Tab>("live");
  const [status, setStatus] = useState<{ models: string; model: string; location: string } | null>(null);
  const [offline, setOffline] = useState(false);
  const clock = useClock();

  useEffect(() => {
    const h = window.location.hash.replace("#", "") as Tab;
    if (TABS.some((t) => t.id === h)) setTab(h);
    let alive = true;
    const poll = async () => {
      try { const s = await api.status(); if (alive) { setStatus(s); setOffline(false); } }
      catch { if (alive) setOffline(true); }
    };
    poll();
    const id = setInterval(poll, 4000);
    return () => { alive = false; clearInterval(id); };
  }, []);

  const go = (t: Tab) => { setTab(t); history.replaceState(null, "", `#${t}`); };

  return (
    <div className="relative min-h-screen bg-void">
      {/* HUD backdrop */}
      <div className="pointer-events-none fixed inset-0 z-0">
        <div className="absolute inset-0 bg-[radial-gradient(1200px_600px_at_70%_-10%,rgba(34,211,238,0.10),transparent_60%),radial-gradient(900px_500px_at_0%_110%,rgba(255,59,92,0.06),transparent_60%)]" />
        <div className="hud-grid absolute inset-0" />
        <div className="scanlines absolute inset-0" />
        {["left-4 top-4 border-l border-t", "right-4 top-4 border-r border-t", "left-4 bottom-4 border-l border-b", "right-4 bottom-4 border-r border-b"].map((c) => (
          <div key={c} className={`absolute h-6 w-6 border-cyan/50 ${c}`} />
        ))}
      </div>

      <header className="sticky top-0 z-30 px-4 pt-4 md:px-8" data-ui>
        <nav className="glass flex flex-wrap items-center justify-between gap-3 rounded-full px-4 py-2.5 md:px-5">
          <Link href="/" className="flex items-center gap-3" onClick={() => blip("select")}>
            <span className="grid h-7 w-7 place-items-center rounded-full border border-cyan/50">
              <span className="h-2 w-2 rounded-full bg-cyan shadow-[0_0_12px_#22d3ee]" />
            </span>
            <span className="font-mono text-[12px] tracking-[0.3em] text-slate-100">SENTINEL<span className="text-cyan">//</span>CONSOLE</span>
          </Link>
          <div className="order-3 flex w-full gap-1 overflow-x-auto md:order-none md:w-auto">
            {TABS.map((t, i) => (
              <button key={t.id} onMouseEnter={() => blip("hover")} onClick={() => { blip("select"); go(t.id); }}
                      className={`whitespace-nowrap rounded-full px-3 py-1.5 font-mono text-[11px] uppercase tracking-[0.16em] transition ${
                        tab === t.id ? "bg-cyan/15 text-cyan shadow-[inset_0_0_0_1px_rgba(34,211,238,.4)]" : "text-slate-400 hover:text-slate-100"}`}>
                <span className="mr-1.5 text-slate-600">0{i + 1}</span>{t.label}
              </button>
            ))}
          </div>
          <div className="flex items-center gap-2">
            <span className="tag hidden sm:inline-flex" title={status?.model}>
              <span className={`h-1.5 w-1.5 rounded-full ${offline ? "bg-alert" : status?.models === "ready" ? "bg-acid" : "bg-amber animate-blink"}`} />
              {offline ? "API OFFLINE" : status?.models === "ready" ? "MODELS READY" : "LOADING MODELS"}
            </span>
            <AudioToggle />
          </div>
        </nav>
      </header>

      <main className="relative z-10 px-4 pb-10 pt-6 md:px-8">
        {offline && (
          <div className="glass mb-6 border-alert/40 p-4 font-mono text-[12px] text-alert" data-ui>
            Detection API not reachable. Start everything with <span className="text-slate-100">python server.py</span> in the project folder.
          </div>
        )}
        {/* all tabs stay mounted so a running analysis or live session survives tab switches */}
        <div className={tab === "live" ? "" : "hidden"}><LiveTab active={tab === "live"} /></div>
        <div className={tab === "analyse" ? "" : "hidden"}><AnalyseTab /></div>
        <div className={tab === "alerts" ? "" : "hidden"}><AlertsTab active={tab === "alerts"} /></div>
        <div className={tab === "settings" ? "" : "hidden"}><SettingsTab /></div>
      </main>

      <footer className="micro relative z-10 hidden justify-between px-8 pb-8 md:flex">
        <span><span className="text-cyan">LOC</span> {status?.location ?? "—"}</span>
        <span className="flex items-center gap-2"><span className="h-2 w-2 rounded-full bg-alert animate-blink" />REC {clock}</span>
      </footer>
    </div>
  );
}
