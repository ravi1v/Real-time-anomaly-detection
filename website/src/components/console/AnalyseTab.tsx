"use client";
import { useEffect, useMemo, useRef, useState } from "react";
import { api, API, EVENT_ICON, pretty, SEV_COLOR, type AnalysisJob, type VideoGroup } from "@/lib/api";
import { Btn, inputCls, Panel, Sev, Toggle } from "./ui";
import LineChart from "./LineChart";

const SCENE_COLORS = ["#3987e5", "#d95926", "#199e70", "#c98500"];   // categorical slots 1-4 (dark)

export default function AnalyseTab() {
  const [videos, setVideos] = useState<VideoGroup[]>([]);
  const [path, setPath] = useState("");
  const [send, setSend] = useState(false);
  const [job, setJob] = useState<AnalysisJob | null>(null);
  const [err, setErr] = useState("");
  const [uploading, setUploading] = useState(false);
  const [threshold, setThreshold] = useState(0.7);
  const fileInput = useRef<HTMLInputElement>(null);

  // restore the last analysis after a reload (results stay on the server)
  useEffect(() => {
    const id = sessionStorage.getItem("sentinel.job");
    if (id) api.job(id).then(setJob).catch(() => sessionStorage.removeItem("sentinel.job"));
  }, []);

  const loadVideos = (select?: string) =>
    api.videos().then((g) => { setVideos(g); setPath((p) => select || p || g[0]?.items[0]?.path || ""); });
  useEffect(() => { loadVideos(); api.settings().then((s) => setThreshold(s.threshold)).catch(() => {}); }, []);

  // poll the running job
  useEffect(() => {
    if (!job || job.status !== "running") return;
    const id = setInterval(async () => {
      try { setJob(await api.job(job.id)); } catch (e) { setErr((e as Error).message); }
    }, 700);
    return () => clearInterval(id);
  }, [job]);

  const run = async () => {
    setErr("");
    try {
      const { id } = await api.analyse(path, send);
      sessionStorage.setItem("sentinel.job", id);
      setJob({ id, status: "running", progress: 0, video: path });
    }
    catch (e) { setErr((e as Error).message); }
  };

  const onUpload = async (f?: File) => {
    if (!f) return;
    setUploading(true); setErr("");
    try { const { path: p } = await api.upload(f); await loadVideos(p); setPath(p); }
    catch (e) { setErr((e as Error).message); }
    finally { setUploading(false); }
  };

  const tl = job?.timeline ?? [];
  const sceneSeries = useMemo(() => {
    if (!tl.length) return [];
    const keys = Object.keys(tl[0]).filter((k) => k.startsWith("c_") && k !== "c_Normal");
    return keys.map((k) => ({ k, max: Math.max(...tl.map((r) => Number(r[k] ?? 0))) }))
      .filter((s) => s.max >= 0.3).sort((a, b) => b.max - a.max).slice(0, 4)
      .map((s, i) => ({ key: s.k, label: pretty(s.k.slice(2)), color: SCENE_COLORS[i] }));
  }, [tl]);
  const running = job?.status === "running";

  return (
    <div className="space-y-5">
      <Panel title="// Analyse a recorded video" right={<span className="micro">BiGRU + CLIP + fire detector</span>}>
        <div className="flex flex-wrap items-center gap-3">
          <select className={`${inputCls} max-w-xl flex-1`} value={path} disabled={running} onChange={(e) => setPath(e.target.value)}>
            {videos.map((g) => (
              <optgroup key={g.group} label={g.group}>
                {g.items.map((v) => <option key={v.path} value={v.path}>{v.label}</option>)}
              </optgroup>
            ))}
          </select>
          <input ref={fileInput} type="file" accept="video/*" className="hidden" onChange={(e) => onUpload(e.target.files?.[0])} />
          <Btn onClick={() => fileInput.current?.click()} disabled={uploading || running}>{uploading ? "Uploading…" : "⤒ Upload"}</Btn>
          <Toggle checked={send} onChange={setSend} label="Send alerts" />
          <Btn variant="primary" onClick={run} disabled={!path || running}>{running ? "Analysing…" : "▶ Analyse"}</Btn>
        </div>
        {running && (
          <div className="mt-5">
            <div className="micro mb-2 flex justify-between"><span>Processing {job?.video}</span><span className="text-cyan">{Math.round((job?.progress ?? 0) * 100)}%</span></div>
            <div className="h-1.5 overflow-hidden rounded-full bg-white/[0.06]">
              <div className="h-full rounded-full bg-cyan shadow-[0_0_12px_#22d3ee] transition-[width]" style={{ width: `${(job?.progress ?? 0) * 100}%` }} />
            </div>
          </div>
        )}
        {(err || job?.error) && <p className="mt-3 font-mono text-[11px] text-alert">{err || job?.error}</p>}
      </Panel>

      {job?.status === "done" && (
        <>
          <div className="grid grid-cols-2 gap-4 md:grid-cols-4" data-ui>
            {[
              [`${job.info?.duration_s ?? 0}s`, "Video duration"],
              [String(tl.length), "BiGRU checks"],
              [String(job.events?.length ?? 0), "Events detected"],
              [`${job.info?.runtime_s ?? 0}s`, "Processing time"],
            ].map(([v, l]) => (
              <div key={l} className="glass glass-hover p-5"><div className="font-mono text-2xl text-white">{v}</div><div className="micro mt-2">{l}</div></div>
            ))}
          </div>

          {tl.length > 0 ? (
            <>
              <Panel title="// Abnormal score over time" right={<span className="micro">dashed = threshold · lines = alerts</span>}>
                <LineChart data={tl} x="time_s" yLabel="Abnormal score over time" threshold={threshold}
                           series={[{ key: "abnormal_score", label: "Abnormal score", color: "#22d3ee" }]}
                           markers={(job.events ?? []).map((e) => ({ x: e.time_s, label: e.event, color: SEV_COLOR[e.severity] ?? "#ff3b5c" }))} />
              </Panel>
              {sceneSeries.length > 0 && (
                <Panel title="// Scene recogniser - strongest emergency types">
                  <LineChart data={tl} x="time_s" yLabel="Scene scores over time" series={sceneSeries} />
                </Panel>
              )}
            </>
          ) : (
            <Panel><p className="font-mono text-[12px] text-amber">Video shorter than 10 s - not enough frames for one BiGRU check.</p></Panel>
          )}

          <Panel title="// Detected events" right={<span className="micro">{job.events?.length ?? 0}</span>}>
            {!job.events?.length && <p className="font-mono text-[12px] text-acid">No events - the clip looks normal.</p>}
            <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
              {job.events?.map((e, i) => (
                <article key={i} className="overflow-hidden rounded-xl border border-white/10 bg-black/40" style={{ borderTop: `2px solid ${SEV_COLOR[e.severity] ?? "#94a3b8"}` }}>
                  {/* eslint-disable-next-line @next/next/no-img-element */}
                  {e.snapshot && <img src={`${API}${e.snapshot}`} alt={`${e.event} at ${e.time_s}s`} className="aspect-video w-full object-cover" />}
                  <div className="p-3">
                    <div className="flex items-center justify-between">
                      <span className="font-display font-semibold text-white">{EVENT_ICON[e.event] ?? "⚠️"} {pretty(e.event)}</span>
                      <Sev severity={e.severity} />
                    </div>
                    <div className="micro mt-1">at {e.time_s}s</div>
                    <p className="mt-2 text-[11.5px] leading-snug text-slate-400">{e.detail}</p>
                  </div>
                </article>
              ))}
            </div>
          </Panel>
        </>
      )}
    </div>
  );
}
