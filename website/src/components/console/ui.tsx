"use client";
// Small HUD form/data primitives shared by the console tabs.
import type { ReactNode } from "react";
import { blip } from "@/lib/audio";
import { SEV_COLOR } from "@/lib/api";

export function Panel({ title, right, children, className = "" }: { title?: string; right?: ReactNode; children: ReactNode; className?: string }) {
  return (
    <section className={`glass brackets p-5 ${className}`} data-ui>
      {(title || right) && (
        <div className="mb-4 flex items-center justify-between gap-3">
          {title && <h3 className="micro text-cyan">{title}</h3>}
          {right}
        </div>
      )}
      {children}
    </section>
  );
}

export function Btn({ children, onClick, variant = "ghost", disabled, type = "button" }: {
  children: ReactNode; onClick?: () => void; variant?: "primary" | "ghost" | "danger"; disabled?: boolean; type?: "button" | "submit";
}) {
  const v = {
    primary: "bg-cyan text-void hover:audio-glow",
    ghost: "border border-white/15 bg-black/40 text-slate-200 hover:border-cyan/60 hover:text-cyan",
    danger: "border border-alert/50 bg-alert/10 text-alert hover:bg-alert/20",
  }[variant];
  return (
    <button type={type} disabled={disabled} onMouseEnter={() => blip("hover")}
            onClick={() => { blip("select"); onClick?.(); }}
            className={`whitespace-nowrap rounded-full px-4 py-2 font-mono text-[11px] uppercase tracking-[0.18em] transition disabled:cursor-not-allowed disabled:opacity-35 ${v}`}>
      {children}
    </button>
  );
}

export function Seg<T extends string>({ value, options, onChange, disabled }: {
  value: T; options: { value: T; label: string }[]; onChange: (v: T) => void; disabled?: boolean;
}) {
  return (
    <div className="inline-flex flex-wrap gap-1 rounded-full border border-white/10 bg-black/40 p-1">
      {options.map((o) => (
        <button key={o.value} type="button" disabled={disabled}
                onClick={() => { blip("select"); onChange(o.value); }}
                className={`rounded-full px-3 py-1.5 font-mono text-[10.5px] uppercase tracking-[0.16em] transition disabled:opacity-40 ${
                  value === o.value ? "bg-cyan/15 text-cyan shadow-[inset_0_0_0_1px_rgba(34,211,238,.45)]" : "text-slate-400 hover:text-slate-100"}`}>
          {o.label}
        </button>
      ))}
    </div>
  );
}

export const inputCls =
  "w-full rounded-xl border border-white/10 bg-black/50 px-3 py-2.5 font-mono text-[12px] text-slate-100 outline-none transition placeholder:text-slate-600 focus:border-cyan/60 focus:shadow-[0_0_0_3px_rgba(34,211,238,.12)]";

export function Field({ label, hint, children }: { label: string; hint?: string; children: ReactNode }) {
  return (
    <label className="block">
      <span className="micro mb-1.5 block">{label}</span>
      {children}
      {hint && <span className="mt-1 block text-[11px] text-slate-500">{hint}</span>}
    </label>
  );
}

export function Toggle({ checked, onChange, label }: { checked: boolean; onChange: (v: boolean) => void; label: string }) {
  return (
    <button type="button" role="switch" aria-checked={checked} onClick={() => { blip("select"); onChange(!checked); }}
            className="flex items-center gap-3 text-left">
      <span className={`relative h-5 w-9 rounded-full border transition ${checked ? "border-cyan/60 bg-cyan/25" : "border-white/15 bg-black/50"}`}>
        <span className={`absolute top-0.5 h-3.5 w-3.5 rounded-full transition-all ${checked ? "left-[18px] bg-cyan shadow-[0_0_10px_#22d3ee]" : "left-0.5 bg-slate-500"}`} />
      </span>
      <span className="font-mono text-[11px] uppercase tracking-[0.16em] text-slate-300">{label}</span>
    </button>
  );
}

export function Sev({ severity }: { severity?: string | null }) {
  if (!severity) return null;
  const c = SEV_COLOR[severity] ?? "#94a3b8";
  return (
    <span className="tag" style={{ color: c, borderColor: `${c}55` }}>
      <span className="h-1.5 w-1.5 rounded-full" style={{ background: c }} />{severity}
    </span>
  );
}

export function Meter({ label, value, color = "#22d3ee", right }: { label: string; value: number; color?: string; right?: string }) {
  return (
    <div className="grid grid-cols-[120px_1fr_44px] items-center gap-3 font-mono text-[11px] uppercase tracking-wider">
      <span className="truncate text-slate-400">{label}</span>
      <div className="h-1.5 overflow-hidden rounded-full bg-white/[0.06]">
        <div className="h-full rounded-full transition-[width] duration-300" style={{ width: `${Math.min(100, value * 100)}%`, background: color, boxShadow: `0 0 10px ${color}` }} />
      </div>
      <span className="text-right text-slate-200">{right ?? value.toFixed(2)}</span>
    </div>
  );
}
