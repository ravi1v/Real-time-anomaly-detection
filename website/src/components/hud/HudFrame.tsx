"use client";
// Fixed HUD layer: scanlines, grid mask, frame corners, coordinate markers, REC clock,
// vertical scroll gauge. Purely decorative - pointer-events: none.
import { useEffect, useState } from "react";
import { useStore } from "@/lib/store";

function useClock() {
  const [t, setT] = useState("--:--:--");
  useEffect(() => {
    const id = setInterval(() => setT(new Date().toLocaleTimeString("en-GB")), 1000);
    return () => clearInterval(id);
  }, []);
  return t;
}

export default function HudFrame() {
  const progress = useStore((s) => s.progress);
  const section = useStore((s) => s.section);
  const clock = useClock();
  return (
    <div className="pointer-events-none fixed inset-0 z-30 select-none">
      <div className="hud-grid absolute inset-0" />
      <div className="scanlines absolute inset-0" />
      <div className="absolute inset-x-0 top-0 h-24 animate-scan bg-gradient-to-b from-transparent via-cyan/[0.035] to-transparent" />

      {/* frame corners */}
      {[
        "left-4 top-4 border-l border-t",
        "right-4 top-4 border-r border-t",
        "left-4 bottom-4 border-l border-b",
        "right-4 bottom-4 border-r border-b",
      ].map((c) => (
        <div key={c} className={`absolute h-6 w-6 border-cyan/50 ${c}`} />
      ))}

      {/* coordinates + REC */}
      <div className="micro absolute bottom-7 left-8 hidden sm:block">
        <span className="text-cyan">LAT</span> 12.9716°N <span className="ml-3 text-cyan">LON</span> 77.5946°E
        <span className="ml-3 text-slate-500">BLR // CAM-01</span>
        <span className="ml-3 hidden text-slate-500 lg:inline">· DRAG TO ORBIT</span>
      </div>
      <div className="micro absolute bottom-7 right-8 flex items-center gap-2">
        <span className="h-2 w-2 rounded-full bg-alert animate-blink" /> REC {clock}
      </div>

      {/* vertical scroll gauge */}
      <div className="absolute right-6 top-1/2 hidden -translate-y-1/2 flex-col items-center gap-3 md:flex">
        <span className="micro [writing-mode:vertical-rl]">{section.toUpperCase()}</span>
        <div className="relative h-40 w-px bg-white/15">
          <div className="absolute left-0 top-0 w-px bg-cyan shadow-[0_0_10px_#22d3ee]" style={{ height: `${progress * 100}%` }} />
        </div>
        <span className="micro text-cyan">{String(Math.round(progress * 100)).padStart(3, "0")}</span>
      </div>
    </div>
  );
}
