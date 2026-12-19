"use client";
// Web Audio engine (no files). Everything is silent until the user switches sound on.
//   - ambient: detuned drone through a sweeping low-pass filter, pulsing like a scanner
//   - blips: hover / select / alert ticks
//   - analyser: every sound passes through it; getLevel() / getBands() drive the visuals
import { getState } from "./store";

let ctx: AudioContext | null = null;
let master: GainNode | null = null;
let analyser: AnalyserNode | null = null;
let data: Uint8Array | null = null;
let drone: { stop: () => void } | null = null;

function ensure() {
  if (!ctx) {
    const AC = window.AudioContext || (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
    ctx = new AC();
    master = ctx.createGain();
    master.gain.value = 0.9;
    analyser = ctx.createAnalyser();
    analyser.fftSize = 2048;                 // ~23 Hz per bin: resolves the low drone
    analyser.smoothingTimeConstant = 0.82;
    master.connect(analyser);
    analyser.connect(ctx.destination);
    data = new Uint8Array(analyser.frequencyBinCount);
  }
  return ctx;
}

export function unlockAudio() {
  if (typeof window !== "undefined") ensure().resume();
}

export function startAmbient() {
  const ac = ensure();
  if (drone || !master) return;
  const t = ac.currentTime;
  const out = ac.createGain();
  out.gain.setValueAtTime(0, t);
  out.gain.linearRampToValueAtTime(0.06, t + 2.5);

  const lp = ac.createBiquadFilter();
  lp.type = "lowpass"; lp.frequency.value = 380; lp.Q.value = 7;
  const lfo = ac.createOscillator(); lfo.frequency.value = 0.07;
  const lfoAmt = ac.createGain(); lfoAmt.gain.value = 280;
  lfo.connect(lfoAmt).connect(lp.frequency);

  const oscs = ([[55, "sawtooth"], [55.35, "sawtooth"], [82.4, "triangle"], [110.2, "sine"]] as const).map(([f, type]) => {
    const o = ac.createOscillator(); o.type = type; o.frequency.value = f; o.connect(lp); o.start(); return o;
  });

  // scanner heartbeat: slow amplitude pulse
  const am = ac.createGain(); am.gain.value = 0.65;
  const pulse = ac.createOscillator(); pulse.frequency.value = 0.55;
  const pulseAmt = ac.createGain(); pulseAmt.gain.value = 0.35;
  pulse.connect(pulseAmt).connect(am.gain);

  lp.connect(am).connect(out).connect(master);
  lfo.start(); pulse.start();

  drone = {
    stop: () => {
      const t2 = ac.currentTime;
      out.gain.cancelScheduledValues(t2);
      out.gain.setTargetAtTime(0, t2, 0.35);
      setTimeout(() => [...oscs, lfo, pulse].forEach((o) => o.stop()), 1800);
    },
  };
}

export function stopAmbient() {
  drone?.stop();
  drone = null;
}

export function blip(kind: "hover" | "select" | "alert" = "hover") {
  if (!getState().sound || typeof window === "undefined") return;
  const ac = ensure();
  if (!master) return;
  const t = ac.currentTime;
  const osc = ac.createOscillator();
  const gain = ac.createGain();
  const cfg = {
    hover: { f0: 1800, f1: 2400, dur: 0.05, vol: 0.03, type: "square" as OscillatorType },
    select: { f0: 520, f1: 1040, dur: 0.14, vol: 0.07, type: "triangle" as OscillatorType },
    alert: { f0: 880, f1: 440, dur: 0.24, vol: 0.06, type: "sawtooth" as OscillatorType },
  }[kind];
  osc.type = cfg.type;
  osc.frequency.setValueAtTime(cfg.f0, t);
  osc.frequency.exponentialRampToValueAtTime(cfg.f1, t + cfg.dur);
  gain.gain.setValueAtTime(cfg.vol, t);
  gain.gain.exponentialRampToValueAtTime(0.0001, t + cfg.dur);
  osc.connect(gain).connect(master);
  osc.start(t);
  osc.stop(t + cfg.dur + 0.02);
}

// ---------- analysis (cached once per animation frame) ----------
let level = 0;
let lastT = -1;
const bands = new Float32Array(8);

function analyse() {
  const now = performance.now();
  if (now - lastT < 8) return;          // already computed this frame
  lastT = now;
  if (!analyser || !data || !getState().sound) {
    level *= 0.9;
    for (let i = 0; i < bands.length; i++) bands[i] *= 0.88;
    return;
  }
  analyser.getByteFrequencyData(data);
  // octave bands (bins 1-2, 2-4, 4-8 ... 128-256  ->  ~23 Hz ... ~6 kHz)
  let sum = 0;
  for (let b = 0; b < bands.length; b++) {
    const lo = 1 << b, hi = 2 << b;
    let peak = 0;
    for (let i = lo; i < hi; i++) peak = Math.max(peak, data[i]);
    const v = Math.min(1, Math.max(0, (peak - 60) / 150));   // ignore the noise floor
    bands[b] += (v - bands[b]) * 0.35;
    sum += v;
  }
  const v = Math.min(1, (sum / bands.length) * 0.95);   // drone sits near 0.5, pulse + blips push it up
  level += (v - level) * 0.22;
}

/** smoothed loudness 0..1 (0 when sound is off) */
export function getLevel() { analyse(); return level; }
/** 8 smoothed frequency bands 0..1 */
export function getBands() { analyse(); return bands; }
