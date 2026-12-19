"use client";
// Pinned section: scrolling steps through the 12 feeds; the 3D ring turns to each one.
// Click a panel / list item or use the arrow keys to jump.
import { useEffect, useRef } from "react";
import gsap from "gsap";
import { ScrollTrigger } from "gsap/ScrollTrigger";
import { feeds, SEVERITY_COLOR } from "@/lib/data";
import { getState, setState, useStore } from "@/lib/store";
import { goToFeed, registerFeedNavigator } from "@/lib/nav";
import { getLenis } from "@/components/SmoothScroll";
import { Scramble, SeverityBadge } from "@/components/ui/primitives";
import { blip } from "@/lib/audio";

gsap.registerPlugin(ScrollTrigger);
const N = feeds.length;
const CHANNEL = ["", "FIRE BRIGADE (1)", "AMBULANCE (2)", "POLICE (3)"];

export default function Feeds() {
  const ref = useRef<HTMLElement>(null);
  const card = useRef<HTMLDivElement>(null);
  const active = useStore((s) => s.active);
  const hovered = useStore((s) => s.hovered);
  const f = feeds[active];

  useEffect(() => {
    const st = ScrollTrigger.create({
      trigger: ref.current,
      start: "top top",
      end: `+=${N * 60}%`,
      pin: true,
      scrub: true,
      onUpdate: (self) => setState({ active: Math.min(N - 1, Math.floor(self.progress * N)) }),
      onToggle: (self) => self.isActive && setState({ section: "feeds" }),
    });
    // scroll position of feed i = middle of its slice of the pinned range
    registerFeedNavigator((i) => {
      const j = Math.max(0, Math.min(N - 1, i));
      const y = st.start + (st.end - st.start) * ((j + 0.5) / N);
      getLenis()?.scrollTo(y, { duration: 1.2 });
    });
    const onKey = (e: KeyboardEvent) => {
      if (getState().section !== "feeds") return;
      const a = getState().active;
      if (e.key === "ArrowRight" || e.key === "ArrowDown") { e.preventDefault(); blip("select"); goToFeed(a + 1); }
      if (e.key === "ArrowLeft" || e.key === "ArrowUp") { e.preventDefault(); blip("select"); goToFeed(a - 1); }
    };
    window.addEventListener("keydown", onKey);
    return () => { st.kill(); registerFeedNavigator(null); window.removeEventListener("keydown", onKey); };
  }, []);

  // seamless card transition on every feed change
  useEffect(() => {
    if (!card.current) return;
    gsap.fromTo(card.current, { opacity: 0.2, x: -16, filter: "blur(6px)" },
      { opacity: 1, x: 0, filter: "blur(0px)", duration: 0.5, ease: "power3.out" });
  }, [active]);

  const color = SEVERITY_COLOR[f.severity];

  return (
    <section ref={ref} id="feeds" className="relative h-screen w-full overflow-hidden">
      <div className="absolute inset-x-0 top-24 px-6 md:px-14">
        <p className="micro text-cyan">// 02 — Detection feeds</p>
        <p className="micro mt-1">Scroll, click a monitor, or use ← → to switch channel</p>
      </div>

      {/* active feed card */}
      <div className="absolute bottom-10 left-5 right-5 md:bottom-16 md:left-14 md:right-auto md:w-[400px]" data-ui>
        <div ref={card} className="glass brackets p-6">
          <div className="flex items-center justify-between">
            <span className="micro">CH-{String(active + 1).padStart(2, "0")} / {String(N).padStart(2, "0")}</span>
            <SeverityBadge severity={f.severity} />
          </div>
          <h2 className="mt-4 font-display text-4xl font-bold tracking-tight text-white md:text-5xl" style={{ textShadow: `0 0 28px ${color}55` }}>
            <Scramble text={f.label} />
          </h2>
          <p className="mt-3 text-sm leading-relaxed text-slate-400">{f.description}</p>
          <dl className="mt-5 grid grid-cols-2 gap-px overflow-hidden rounded-xl border border-white/10 bg-white/10 font-mono text-[11px]">
            {[
              ["ALERT AT", f.severity === "CLEAR" ? "—" : `${f.alertAt}s in clip`],
              ["CHANNEL", f.code ? CHANNEL[f.code] : "NO ALERT"],
              ["E-MAIL", f.severity === "CLEAR" ? "—" : "SENT ✓"],
              ["SOURCE", f.source.startsWith("http") ? "YOUTUBE CCTV" : "TEST VIDEO"],
            ].map(([k, v]) => (
              <div key={k} className="bg-void/80 px-3 py-2.5">
                <dt className="text-slate-500">{k}</dt>
                <dd className="mt-0.5 text-slate-200">{v}</dd>
              </div>
            ))}
          </dl>
          {f.source.startsWith("http") && (
            <a href={f.source} target="_blank" rel="noreferrer" className="micro mt-4 inline-block text-cyan hover:underline">
              Watch source clip ↗
            </a>
          )}
        </div>
      </div>

      {/* channel index */}
      <ol className="glass absolute bottom-16 right-14 hidden flex-col gap-0.5 p-2 lg:flex" data-ui>
        {feeds.map((x, i) => (
          <li key={x.id}>
            <button
              onMouseEnter={() => { blip("hover"); setState({ hovered: i }); }}
              onMouseLeave={() => setState({ hovered: null })}
              onClick={() => { blip("select"); goToFeed(i); }}
              className={`group flex w-56 items-center gap-3 rounded-lg px-3 py-1.5 text-left font-mono text-[11px] uppercase tracking-[0.14em] transition ${
                i === active ? "bg-white/[0.07] text-white" : hovered === i ? "text-cyan" : "text-slate-500 hover:text-slate-200"}`}
            >
              <span className="h-1.5 w-1.5 rounded-full transition" style={{ background: i === active ? SEVERITY_COLOR[x.severity] : "#334155", boxShadow: i === active ? `0 0 10px ${SEVERITY_COLOR[x.severity]}` : "none" }} />
              <span className="text-slate-600">{String(i + 1).padStart(2, "0")}</span>
              {x.label}
            </button>
          </li>
        ))}
      </ol>
    </section>
  );
}
