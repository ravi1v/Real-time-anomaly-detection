"use client";
import { useEffect, useRef } from "react";
import gsap from "gsap";
import { useSection } from "@/lib/useSection";
import { HudButton } from "@/components/ui/primitives";
import { CONSOLE_URL, feeds, newAll } from "@/lib/data";
import { getLenis } from "@/components/SmoothScroll";

export default function Hero() {
  const ref = useRef<HTMLElement>(null);
  useSection(ref, "hero");

  useEffect(() => {
    const ctx = gsap.context(() => {
      gsap.from("[data-intro]", { opacity: 0, y: 30, filter: "blur(10px)", duration: 1.2, ease: "power3.out", stagger: 0.1, delay: 0.2 });
    }, ref);
    return () => ctx.revert();
  }, []);

  return (
    <section ref={ref} id="hero" className="relative flex min-h-[125svh] items-end px-6 pb-24 pt-32 md:min-h-screen md:px-14 md:pb-28">
      {/* legibility veil: darkens the left side where the copy sits */}
      <div className="pointer-events-none absolute inset-0 bg-gradient-to-t from-void/95 via-void/60 to-transparent md:bg-gradient-to-r md:from-void/90 md:via-void/30" />
      <div className="relative max-w-3xl">
        <div data-intro className="mb-6 flex flex-wrap gap-2">
          <span className="tag"><span className="h-1.5 w-1.5 rounded-full bg-acid animate-blink" />SYS.ONLINE</span>
          <span className="tag">BiGRU + CLIP</span>
          <span className="tag">{feeds.length - 1} alert types</span>
          <span className="tag">3 checks / s</span>
        </div>
        <p data-intro className="micro mb-4 text-cyan">// Real-time public safety surveillance</p>
        <h1 data-intro className="font-display text-[13vw] font-bold leading-[0.86] tracking-[-0.045em] text-white md:text-[8.2vw]">
          See the<br />
          <span className="bg-gradient-to-r from-cyan via-cyan-soft to-acid bg-clip-text text-transparent">incident</span>
          <span className="text-alert">.</span>
        </h1>
        <p data-intro className="mt-7 max-w-xl text-base leading-relaxed text-slate-400 md:text-lg">
          Every CCTV frame is read by a trained BiGRU and a CLIP scene recogniser. Fights, weapons, fire,
          crashes, collapses, stampedes - named within seconds, with e-mail, SMS, buzzer and desktop alerts.
        </p>
        <div data-intro className="mt-9 flex flex-wrap items-center gap-3">
          <HudButton variant="primary" onClick={() => {
            const el = document.getElementById("feeds");
            if (el) getLenis()?.scrollTo(el, { duration: 1.6 });
          }}>Scan the feeds ↓</HudButton>
          <HudButton href={CONSOLE_URL}>Open live console</HudButton>
        </div>
        <div data-intro className="mt-12 flex gap-10 font-mono">
          {[
            [`${Math.round(newAll["detection %"])}%`, "incidents detected"],
            [`${Math.round(newAll["correct type %"])}%`, "correct type"],
            [`${Math.round(newAll["false alarm %"])}%`, "false alarms"],
          ].map(([v, l]) => (
            <div key={l}>
              <div className="text-2xl text-white md:text-3xl">{v}</div>
              <div className="micro mt-1">{l}</div>
            </div>
          ))}
        </div>
      </div>
    </section>
  );
}
