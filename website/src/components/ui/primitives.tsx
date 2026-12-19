"use client";
import { useEffect, useRef, useState, type ReactNode } from "react";
import { blip } from "@/lib/audio";
import { SEVERITY_COLOR, type Severity } from "@/lib/data";

export function SeverityBadge({ severity }: { severity: Severity }) {
  const c = SEVERITY_COLOR[severity];
  return (
    <span className="tag" style={{ color: c, borderColor: `${c}55`, boxShadow: `0 0 18px -6px ${c}` }}>
      <span className="h-1.5 w-1.5 rounded-full animate-blink" style={{ background: c }} />
      {severity}
    </span>
  );
}

type BtnProps = {
  children: ReactNode;
  href?: string;
  onClick?: () => void;
  variant?: "primary" | "ghost";
  external?: boolean;
};

/** HUD button: glow + sweep on hover, synthesised blip if sound is on */
export function HudButton({ children, href, onClick, variant = "ghost", external }: BtnProps) {
  const cls =
    "group relative inline-flex items-center gap-3 overflow-hidden whitespace-nowrap rounded-full px-5 py-2.5 font-mono text-[11px] uppercase tracking-[0.2em] transition duration-300 " +
    (variant === "primary"
      ? "bg-cyan text-void hover:audio-glow"
      : "border border-white/15 bg-black/40 text-slate-200 backdrop-blur hover:border-cyan/60 hover:text-cyan");
  const inner = (
    <>
      <span className="pointer-events-none absolute inset-y-0 -left-1/2 w-1/3 -skew-x-12 bg-white/30 opacity-0 transition-all duration-500 group-hover:left-[120%] group-hover:opacity-100" />
      {children}
    </>
  );
  const common = { className: cls, onMouseEnter: () => blip("hover"), "data-ui": true };
  if (href)
    return (
      <a href={href} {...common} {...(external ? { target: "_blank", rel: "noreferrer" } : {})}
         onClick={() => blip("select")}>{inner}</a>
    );
  return (
    <button type="button" {...common} onClick={() => { blip("select"); onClick?.(); }}>{inner}</button>
  );
}

const GLYPHS = "!<>-_\\/[]{}=+*^?#01";

/** decodes text with a short glyph scramble whenever `text` changes */
export function Scramble({ text, className }: { text: string; className?: string }) {
  const [out, setOut] = useState(text);
  const frame = useRef(0);
  useEffect(() => {
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) { setOut(text); return; }
    let f = 0;
    const total = 18;
    const tick = () => {
      f++;
      const reveal = Math.floor((f / total) * text.length);
      setOut(text.split("").map((ch, i) =>
        i < reveal || ch === " " ? ch : GLYPHS[Math.floor(Math.random() * GLYPHS.length)]).join(""));
      if (f < total) frame.current = requestAnimationFrame(tick);
      else setOut(text);
    };
    frame.current = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(frame.current);
  }, [text]);
  return <span className={className}>{out}</span>;
}
