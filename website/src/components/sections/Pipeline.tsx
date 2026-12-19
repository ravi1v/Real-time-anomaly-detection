"use client";
import { useRef } from "react";
import { useSection } from "@/lib/useSection";
import { blip } from "@/lib/audio";

const STEPS = [
  { k: "INPUT", t: "Camera", d: "Webcam, IP camera (RTSP), video file or screen capture - sampled 3 times per second." },
  { k: "MODEL A", t: "BiGRU", d: "MobileNetV2 features over a 10-second window, trained on UCF-Crime: is this abnormal?" },
  { k: "MODEL B", t: "Scene recogniser", d: "CLIP ViT-B/32, zero-shot: names the emergency - fight, weapon, fire, crash, collapse." },
  { k: "SENSOR", t: "Fire detector", d: "Flame colour + flicker on every frame, confirmed by the scene recogniser." },
  { k: "OUTPUT", t: "Alerts", d: "E-mail with snapshot, SMS, NodeMCU buzzer, desktop popup and an auditable alert log." },
];

export default function Pipeline() {
  const ref = useRef<HTMLElement>(null);
  useSection(ref, "pipeline");
  return (
    <section ref={ref} id="pipeline" className="relative min-h-screen px-6 py-32 md:px-14">
      <p data-reveal className="micro text-cyan">// 03 — Pipeline</p>
      <h2 data-reveal className="mt-4 max-w-3xl font-display text-5xl font-bold leading-[0.95] tracking-tight text-white md:text-7xl">
        Two models.<br /><span className="text-slate-500">One decision.</span>
      </h2>
      <div className="relative mt-16 grid gap-4 md:grid-cols-5">
        <div className="absolute left-0 right-0 top-10 hidden h-px bg-gradient-to-r from-transparent via-cyan/50 to-transparent md:block" />
        {STEPS.map((s, i) => (
          <article key={s.t} data-reveal data-ui onMouseEnter={() => blip("hover")} className="glass glass-hover brackets group p-5">
            <div className="flex items-center justify-between">
              <span className="micro">{String(i + 1).padStart(2, "0")}</span>
              <span className="micro text-cyan">{s.k}</span>
            </div>
            <div className="mt-6 h-px w-8 bg-cyan transition-all duration-500 group-hover:w-full" />
            <h3 className="mt-5 font-display text-xl font-semibold text-white">{s.t}</h3>
            <p className="mt-2 text-sm leading-relaxed text-slate-400">{s.d}</p>
          </article>
        ))}
      </div>
      <p data-reveal className="glass mt-6 max-w-2xl px-5 py-4 font-mono text-[11.5px] leading-relaxed text-slate-400">
        Fusion: the BiGRU&apos;s generic &quot;anomaly&quot; takes the scene recogniser&apos;s label when CLIP is ≥ 50% sure;
        a BiGRU alert is vetoed when CLIP is ≥ 90% sure the scene is normal. 30 s cooldown per alert type.
      </p>
    </section>
  );
}
