"use client";
import { getLenis } from "@/components/SmoothScroll";
import { HudButton } from "@/components/ui/primitives";
import { useEffect, useRef } from "react";
import { blip, getBands, startAmbient, stopAmbient, unlockAudio } from "@/lib/audio";
import { CONSOLE_URL } from "@/lib/data";
import { setState, useStore } from "@/lib/store";

const LINKS = [
  { id: "feeds", label: "Feeds" },
  { id: "pipeline", label: "Pipeline" },
  { id: "results", label: "Results" },
  { id: "launch", label: "Console" },
];

/** live 5-bar equaliser fed by the audio analyser (flat when sound is off) */
function Equaliser({ on }: { on: boolean }) {
  const bars = useRef<(HTMLSpanElement | null)[]>([]);
  useEffect(() => {
    let id = 0;
    const tick = () => {
      const b = getBands();
      bars.current.forEach((el, i) => {
        if (el) el.style.height = `${3 + Math.round(b[i + 2] * 14)}px`;   // bands 2-6 hold the drone + blips
      });
      id = requestAnimationFrame(tick);
    };
    id = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(id);
  }, []);
  return (
    <>
      {[0, 1, 2, 3, 4].map((i) => (
        <span key={i} ref={(el) => { bars.current[i] = el; }}
              className={`w-[2px] rounded-full transition-colors ${on ? "bg-cyan shadow-[0_0_6px_#22d3ee]" : "bg-slate-600"}`}
              style={{ height: 3 }} />
      ))}
    </>
  );
}

export default function NavBar() {
  const sound = useStore((s) => s.sound);
  const section = useStore((s) => s.section);
  const go = (id: string) => {
    const el = document.getElementById(id);
    if (el) getLenis()?.scrollTo(el, { duration: 1.6 });
  };
  return (
    <header className="fixed inset-x-0 top-0 z-40 px-5 pt-5 md:px-10" data-ui>
      <nav className="glass flex items-center justify-between gap-4 rounded-full px-4 py-2.5 md:px-6">
        <button className="flex items-center gap-3" onClick={() => getLenis()?.scrollTo(0, { duration: 1.6 })}>
          <span className="grid h-7 w-7 place-items-center rounded-full border border-cyan/50">
            <span className="h-2 w-2 rounded-full bg-cyan shadow-[0_0_12px_#22d3ee]" />
          </span>
          <span className="font-mono text-[12px] tracking-[0.3em] text-slate-100">
            SENTINEL<span className="text-cyan">//</span>PSS
          </span>
        </button>

        <ul className="hidden items-center gap-1 md:flex">
          {LINKS.map((l, i) => (
            <li key={l.id}>
              <button
                onMouseEnter={() => blip("hover")}
                onClick={() => { blip("select"); go(l.id); }}
                className={`rounded-full px-3 py-1.5 font-mono text-[11px] uppercase tracking-[0.18em] transition hover:text-cyan ${
                  section === l.id ? "text-cyan" : "text-slate-400"}`}
              >
                <span className="mr-1.5 text-slate-600">0{i + 1}</span>{l.label}
              </button>
            </li>
          ))}
        </ul>

        <div className="flex items-center gap-2">
          <button
            aria-pressed={sound}
            aria-label="Toggle interface sound"
            onClick={() => {
              unlockAudio();
              if (sound) stopAmbient(); else startAmbient();
              setState({ sound: !sound });
              setTimeout(() => blip("select"), 30);
            }}
            className="hidden h-9 items-center gap-[3px] rounded-full border border-white/10 px-3 transition hover:border-cyan/50 sm:flex"
            title={sound ? "Sound on" : "Sound off"}
          >
            <Equaliser on={sound} />
            <span className="micro ml-1.5 hidden lg:inline">{sound ? "AUDIO ON" : "AUDIO"}</span>
          </button>
          <HudButton href={CONSOLE_URL} variant="primary"><span className="hidden sm:inline">Launch</span> console ↗</HudButton>
        </div>
      </nav>
    </header>
  );
}
