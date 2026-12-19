"use client";
import { useRef } from "react";
import { useSection } from "@/lib/useSection";
import { activities, bigru, newAll, oldAll } from "@/lib/data";

function Bar({ value, tone = "cyan" }: { value: number; tone?: "cyan" | "slate" | "alert" }) {
  const c = tone === "cyan" ? "bg-cyan shadow-[0_0_12px_#22d3ee]" : tone === "alert" ? "bg-alert" : "bg-slate-600";
  return (
    <div className="h-1.5 w-full overflow-hidden rounded-full bg-white/[0.06]">
      <div className={`h-full rounded-full ${c}`} style={{ width: `${value}%` }} />
    </div>
  );
}

export default function Results() {
  const ref = useRef<HTMLElement>(null);
  useSection(ref, "results");
  const crimes = activities.filter((a) => !a.Activity.startsWith("Normal"));
  const normal = activities.find((a) => a.Activity.startsWith("Normal"));
  const compare = [
    ["Incidents detected", oldAll["detection %"], newAll["detection %"], newAll["incidents detected"]],
    ["Correct emergency type", oldAll["correct type %"], newAll["correct type %"], newAll["correct type"]],
    ["Normal videos with a false alarm", oldAll["false alarm %"], newAll["false alarm %"], newAll["normal videos with false alarm"]],
  ] as const;

  return (
    <section ref={ref} id="results" className="relative min-h-screen px-6 py-32 md:px-14">
      <p data-reveal className="micro text-cyan">// 04 — Results</p>
      <h2 data-reveal className="mt-4 max-w-4xl font-display text-5xl font-bold leading-[0.95] tracking-tight text-white md:text-7xl">
        Measured on real footage<span className="text-cyan">.</span>
      </h2>

      <div className="mt-14 grid gap-4 lg:grid-cols-[1.1fr_1fr]">
        {/* old vs new */}
        <div data-reveal className="glass brackets p-6 md:p-8" data-ui>
          <div className="flex items-center justify-between">
            <span className="micro">45 YouTube CCTV videos · 33 incidents · 12 normal</span>
            <span className="tag">old → new</span>
          </div>
          <div className="mt-8 space-y-7">
            {compare.map(([label, o, n, frac]) => (
              <div key={label}>
                <div className="flex items-baseline justify-between">
                  <span className="text-sm text-slate-300">{label}</span>
                  <span className="font-mono text-3xl text-white">{Math.round(n)}%<span className="ml-2 text-xs text-slate-500">{frac}</span></span>
                </div>
                <div className="mt-3 space-y-1.5">
                  <Bar value={o} tone="slate" />
                  <Bar value={n} tone={label.startsWith("Normal") ? "alert" : "cyan"} />
                </div>
                <div className="micro mt-1.5 flex justify-between"><span>old {Math.round(o)}%</span><span>new {Math.round(n)}%</span></div>
              </div>
            ))}
          </div>
          <p className="mt-8 text-xs leading-relaxed text-slate-500">
            Thresholds were tuned on half of the videos; the other half was held out. Small test set - expect
            variation on other cameras. Weakest type: medical emergency (2/5).
          </p>
        </div>

        {/* anomaly activity per crime type */}
        <div data-reveal className="glass p-6 md:p-8" data-ui>
          <div className="flex items-center justify-between">
            <span className="micro">Anomaly activity · UCF-Crime held-out</span>
            <span className="tag">{crimes.reduce((a, c) => a + c.Alerted, 0)}/{crimes.reduce((a, c) => a + c.Videos, 0)} videos</span>
          </div>
          <ul className="mt-6 space-y-3">
            {crimes.map((a) => (
              <li key={a.Activity} className="grid grid-cols-[110px_1fr_56px] items-center gap-3 font-mono text-[11px] uppercase tracking-wider">
                <span className="text-slate-400">{a.Activity}</span>
                <Bar value={a["Detection %"]} />
                <span className="text-right text-slate-200">{Math.round(a["Detection %"])}%</span>
              </li>
            ))}
          </ul>
          {normal && (
            <p className="mt-6 text-xs leading-relaxed text-slate-500">
              BiGRU alone raised an alert on {normal.Alerted} of {normal.Videos} long normal UCF videos ({Math.round(normal["Detection %"])}%) -
              the CLIP veto is what brings false alarms down on real footage.
            </p>
          )}
        </div>
      </div>

      <div data-reveal className="mt-4 grid grid-cols-2 gap-4 md:grid-cols-5" data-ui>
        {[
          [`${bigru.accuracy.toFixed(1)}%`, "BiGRU accuracy"],
          [`${bigru.recall.toFixed(1)}%`, "Recall"],
          [`${bigru.falseAlarm.toFixed(1)}%`, "Clip false alarm"],
          [bigru.clipAuc.toFixed(3), "Clip ROC-AUC"],
          [bigru.macroF1.toFixed(3), "Macro-F1 (4 cls)"],
        ].map(([v, l]) => (
          <div key={l} className="glass glass-hover p-5">
            <div className="font-mono text-2xl text-white">{v}</div>
            <div className="micro mt-2">{l}</div>
          </div>
        ))}
      </div>
    </section>
  );
}
