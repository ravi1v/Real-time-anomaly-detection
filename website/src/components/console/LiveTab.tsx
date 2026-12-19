"use client";
import { useEffect, useRef, useState } from "react";
import { api, EVENT_ICON, pretty, SEV_COLOR, type LiveInfo, type VideoGroup } from "@/lib/api";
import { blip } from "@/lib/audio";
import { Btn, inputCls, Meter, Panel, Seg, Sev } from "./ui";

type Kind = "file" | "webcam" | "screen" | "url";
const IDLE: LiveInfo = { running: false, phase: "idle", events: [], state: {} };
const BIGRU_COLOR: Record<string, string> = { Normal: "#3987e5", Fire: "#d95926", RoadAccidents: "#199e70", Anomaly: "#c98500" };

function statusColor(info: LiveInfo) {
  const s = info.state;
  if (s.alarm && s.severity) return SEV_COLOR[s.severity];
  if (s.status === "Suspicious") return "#ffb020";
  if (s.status === "Normal") return "#a3ff5c";
  return "#94a3b8";
}

export default function LiveTab({ active }: { active: boolean }) {
  const [videos, setVideos] = useState<VideoGroup[]>([]);
  const [kind, setKind] = useState<Kind>("file");
  const [file, setFile] = useState("");
  const [cam, setCam] = useState("0");
  const [url, setUrl] = useState("");
  const [info, setInfo] = useState<LiveInfo>(IDLE);
  const [err, setErr] = useState("");
  const [streamKey, setStreamKey] = useState(0);
  const [flash, setFlash] = useState(false);
  const seen = useRef(0);
  const [threshold, setThreshold] = useState(0.7);

  useEffect(() => {
    api.videos().then((g) => { setVideos(g); setFile((f) => f || g[0]?.items[0]?.path || ""); }).catch(() => {});
    api.settings().then((s) => setThreshold(s.threshold)).catch(() => {});
  }, []);

  // browsers allow only 6 connections per site: hold the stream + event feed open only while this
  // tab is on screen (Live tab selected AND the browser tab visible), release them otherwise
  const [visible, setVisible] = useState(true);
  useEffect(() => {
    const on = () => setVisible(document.visibilityState === "visible");
    on();
    document.addEventListener("visibilitychange", on);
    return () => document.removeEventListener("visibilitychange", on);
  }, []);
  const connected = active && visible;

  // live state via server-sent events
  useEffect(() => {
    if (!connected) return;
    const es = new EventSource(api.eventsUrl());
    es.onmessage = (m) => {
      const d = JSON.parse(m.data) as LiveInfo;
      const n = d.events?.length ?? 0;
      if (n > seen.current && seen.current >= 0 && d.running) {
        blip("alert");
        setFlash(true);
        setTimeout(() => setFlash(false), 900);
      }
      seen.current = n;
      setInfo(d);
    };
    return () => es.close();
  }, [connected]);

  const start = async () => {
    setErr("");
    const value = kind === "file" ? file : kind === "webcam" ? cam : kind === "url" ? url : "";
    try {
      seen.current = 0;
      await api.liveStart(kind, value);
      setStreamKey((k) => k + 1);
    } catch (e) { setErr((e as Error).message); }
  };
  const stop = async () => { await api.liveStop().catch(() => {}); };

  const s = info.state;
  const running = info.running;
  const color = statusColor(info);
  const warming = (s.buffer ?? 0) < (s.sequenceLen ?? 30);

  return (
    <div className="grid gap-5 xl:grid-cols-[1fr_380px]">
      {/* ---------- video + controls ---------- */}
      <div className="space-y-5">
        <Panel title="// Source" right={<span className="micro">{running ? `${info.procFps ?? 0} FPS PROCESSED` : info.phase.toUpperCase()}</span>}>
          <div className="flex flex-wrap items-end gap-3">
            <Seg value={kind} onChange={setKind} disabled={running} options={[
              { value: "file", label: "Video file" }, { value: "webcam", label: "Webcam" },
              { value: "screen", label: "Screen" }, { value: "url", label: "IP camera" }]} />
            <div className="min-w-[220px] flex-1">
              {running && <div className={`${inputCls} text-cyan`}>● {info.source}</div>}
              {!running && kind === "file" && (
                <select className={inputCls} value={file} disabled={running} onChange={(e) => setFile(e.target.value)}>
                  {videos.map((g) => (
                    <optgroup key={g.group} label={g.group}>
                      {g.items.map((v) => <option key={v.path} value={v.path}>{v.label}</option>)}
                    </optgroup>
                  ))}
                </select>
              )}
              {!running && kind === "webcam" && <input className={inputCls} type="number" min={0} max={9} value={cam} disabled={running} onChange={(e) => setCam(e.target.value)} />}
              {!running && kind === "url" && <input className={inputCls} placeholder="rtsp://user:pass@192.168.0.10:554/stream" value={url} disabled={running} onChange={(e) => setUrl(e.target.value)} />}
              {!running && kind === "screen" && <p className="font-mono text-[11px] text-slate-400">Reads the LEFT half of the screen - play a CCTV/YouTube video there and keep this console on the right.</p>}
            </div>
            {running ? <Btn variant="danger" onClick={stop}>■ Stop</Btn> : <Btn variant="primary" onClick={start}>▶ Start</Btn>}
          </div>
          {(err || info.error) && <p className="mt-3 font-mono text-[11px] text-alert">{err || info.error}</p>}
        </Panel>

        <section className={`glass relative overflow-hidden p-2 transition ${flash ? "shadow-[0_0_0_2px_#ff3b5c,0_0_60px_-10px_#ff3b5c]" : ""}`} data-ui>
          <div className="relative aspect-video w-full overflow-hidden rounded-xl bg-black">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            {connected
              ? <img key={streamKey} src={`${api.streamUrl()}?k=${streamKey}`} alt="Live annotated camera feed" className="h-full w-full object-contain" />
              : <div className="grid h-full w-full place-items-center micro">Stream paused while this tab is hidden</div>}
            <div className="pointer-events-none absolute inset-0">
              {["left-3 top-3 border-l-2 border-t-2", "right-3 top-3 border-r-2 border-t-2", "left-3 bottom-3 border-l-2 border-b-2", "right-3 bottom-3 border-r-2 border-b-2"].map((c) => (
                <div key={c} className={`absolute h-5 w-5 ${c}`} style={{ borderColor: color }} />
              ))}
              <div className="micro absolute left-6 top-5 flex items-center gap-2 text-slate-200">
                <span className={`h-2 w-2 rounded-full ${running ? "bg-alert animate-blink" : "bg-slate-600"}`} />
                {running ? "LIVE" : "STANDBY"} · {info.source ?? "NO SOURCE"}
              </div>
              <div className="micro absolute right-6 top-5 text-slate-300">T+{(info.videoTime ?? 0).toFixed(1)}s</div>
              {info.phase === "loading models" && (
                <div className="absolute inset-0 grid place-items-center bg-black/60"><span className="micro animate-blink text-cyan">Loading models…</span></div>
              )}
              {s.alarm && (
                <div className="absolute inset-x-0 bottom-6 flex justify-center">
                  <span className="rounded-md px-4 py-2 font-display text-xl font-bold tracking-wide text-white" style={{ background: `${color}cc`, boxShadow: `0 0 40px ${color}` }}>
                    {EVENT_ICON[s.event ?? ""] ?? "⚠️"} {pretty(s.event ?? "").toUpperCase()} DETECTED
                  </span>
                </div>
              )}
            </div>
          </div>
        </section>

        <Panel title="// Manual test alerts" right={<span className="micro">sends every enabled channel</span>}>
          <div className="flex flex-wrap gap-2">
            {["Anomaly", "Fire", "RoadAccidents", "MedicalEmergency", "Weapon"].map((e) => (
              <Btn key={e} onClick={() => api.testAlert(e)}>{EVENT_ICON[e]} {pretty(e)}</Btn>
            ))}
          </div>
        </Panel>
      </div>

      {/* ---------- telemetry ---------- */}
      <div className="space-y-5">
        <Panel title="// Status">
          <div className="flex items-center justify-between">
            <div className="font-display text-4xl font-bold tracking-tight" style={{ color, textShadow: `0 0 24px ${color}66` }}>
              {s.alarm ? `${EVENT_ICON[s.event ?? ""] ?? ""} ${pretty(s.event ?? "")}` : running ? s.status ?? "…" : "Standby"}
            </div>
            <Sev severity={s.alarm ? s.severity : null} />
          </div>
          <div className="mt-5">
            <div className="micro mb-2 flex justify-between"><span>BiGRU abnormal score</span><span className="text-slate-200">{(s.score ?? 0).toFixed(3)}</span></div>
            <div className="relative h-2 rounded-full bg-white/[0.06]">
              <div className="h-full rounded-full transition-[width] duration-300" style={{ width: `${(s.score ?? 0) * 100}%`, background: (s.score ?? 0) >= threshold ? "#ff3b5c" : "#22d3ee" }} />
              <div className="absolute -top-1 h-4 w-px bg-slate-300" style={{ left: `${threshold * 100}%` }} title={`threshold ${threshold}`} />
            </div>
          </div>
          <div className="mt-4 flex items-center justify-between">
            <span className="micro">Confirmation</span>
            <div className="flex gap-1">
              {Array.from({ length: s.confirmHits ? Math.max(10, s.confirmHits) : 10 }).map((_, i) => (
                <span key={i} className="h-2 w-2 rounded-sm" style={{ background: i < (s.hits ?? 0) ? "#ffb020" : "rgba(255,255,255,.08)" }} />
              ))}
            </div>
          </div>
          {running && warming && (
            <div className="mt-4"><Meter label="Warm-up" value={(s.buffer ?? 0) / (s.sequenceLen ?? 30)} right={`${s.buffer ?? 0}/${s.sequenceLen ?? 30}`} /></div>
          )}
          <div className="mt-4 grid grid-cols-2 gap-px overflow-hidden rounded-xl border border-white/10 bg-white/10 font-mono text-[11px]">
            <div className="bg-void/80 px-3 py-2"><div className="text-slate-500">EVENTS</div><div className="text-slate-100">{s.anomalyCount ?? 0}</div></div>
            <div className="bg-void/80 px-3 py-2"><div className="text-slate-500">FIRE (COLOUR)</div><div className="text-slate-100">{s.fireCount ?? 0}{s.fire ? ` · ${((s.fireRatio ?? 0) * 100).toFixed(1)}%` : ""}</div></div>
          </div>
        </Panel>

        <Panel title="// Scene recogniser (CLIP)">
          <div className="space-y-2.5">
            {(s.scene?.length ? s.scene : [{ name: "Normal", p: 0 }]).map((x) => (
              <Meter key={x.name} label={`${EVENT_ICON[x.name] ?? ""} ${pretty(x.name)}`} value={x.p} color={x.name === "Normal" ? "#a3ff5c" : "#22d3ee"} />
            ))}
          </div>
        </Panel>

        <Panel title="// BiGRU (UCF-Crime)">
          <div className="space-y-2.5">
            {Object.entries(s.bigru ?? { Normal: 0, Fire: 0, RoadAccidents: 0, Anomaly: 0 }).map(([n, p]) => (
              <Meter key={n} label={pretty(n)} value={p} color={BIGRU_COLOR[n]} />
            ))}
          </div>
        </Panel>

        <Panel title="// Alerts this session" right={<span className="micro">{info.events.length}</span>}>
          <ul className="max-h-72 space-y-2 overflow-y-auto pr-1">
            {info.events.length === 0 && <li className="font-mono text-[11px] text-slate-500">No alerts yet.</li>}
            {info.events.map((e, i) => (
              <li key={`${e.time}-${i}`} className="rounded-xl border border-white/10 bg-black/40 p-3" style={{ borderLeft: `2px solid ${SEV_COLOR[e.severity] ?? "#94a3b8"}` }}>
                <div className="flex items-center justify-between">
                  <span className="font-display text-sm font-semibold text-white">{EVENT_ICON[e.event] ?? "⚠️"} {pretty(e.event)}</span>
                  <span className="micro">{e.time} · T+{e.videoTime}s</span>
                </div>
                <p className="mt-1 text-[11.5px] leading-snug text-slate-400">{e.detail}</p>
              </li>
            ))}
          </ul>
          {!!info.channels?.length && (
            <pre className="mt-3 max-h-28 overflow-y-auto whitespace-pre-wrap font-mono text-[10.5px] leading-relaxed text-slate-500">{info.channels.join("\n")}</pre>
          )}
        </Panel>
      </div>
    </div>
  );
}
