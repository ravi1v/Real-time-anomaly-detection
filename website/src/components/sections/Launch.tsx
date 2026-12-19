"use client";
import { useRef } from "react";
import { useSection } from "@/lib/useSection";
import { HudButton } from "@/components/ui/primitives";
import { CONSOLE_URL } from "@/lib/data";

export default function Launch() {
  const ref = useRef<HTMLElement>(null);
  useSection(ref, "launch");
  return (
    <section ref={ref} id="launch" className="relative flex min-h-screen flex-col justify-center px-6 py-32 md:px-14">
      <div className="pointer-events-none absolute inset-0 bg-gradient-to-t from-void/95 via-void/60 to-transparent md:bg-gradient-to-r md:from-void/90 md:via-void/50" />
      <div className="relative">
      <p data-reveal className="micro text-cyan">// 05 — Console</p>
      <h2 data-reveal className="mt-4 max-w-4xl font-display text-6xl font-bold leading-[0.9] tracking-tight text-white md:text-8xl">
        Go live<span className="text-alert animate-blink">_</span>
      </h2>
      <p data-reveal className="mt-6 max-w-xl text-slate-400">
        The operator console is built into this site: live detection on a webcam, IP camera, video file or your
        screen, video analysis, the alert log with snapshots, and every setting.
      </p>
      <div data-reveal className="mt-10 flex flex-wrap items-center gap-3">
        <HudButton href={CONSOLE_URL} variant="primary">Launch console ↗</HudButton>
      </div>
      <div data-reveal className="glass mt-10 max-w-xl p-5 font-mono text-[12px] text-slate-300" data-ui>
        <div className="micro mb-3">Start the whole system</div>
        <div><span className="text-slate-600">$</span> cd &quot;D:\Final year project&quot;</div>
        <div><span className="text-slate-600">$</span> python server.py <span className="text-slate-600"># → http://localhost:8000</span></div>
      </div>
      </div>
      <footer className="micro relative mt-24 flex flex-wrap justify-between gap-4 border-t border-white/10 pt-6">
        <span>Real-time public safety surveillance · final year project</span>
        <span>MobileNetV2 + BiGRU · CLIP ViT-B/32 · OpenCV</span>
      </footer>
    </section>
  );
}
