"use client";
// Tiny global store (no extra dependency). React components subscribe with useStore();
// the 3D render loop reads getState() every frame without causing re-renders.
import { useSyncExternalStore } from "react";

export type Section = "hero" | "feeds" | "pipeline" | "results" | "launch";

export type State = {
  active: number;          // focused feed panel
  hovered: number | null;  // panel under the pointer
  section: Section;        // section currently in view (drives the camera)
  progress: number;        // whole-page scroll progress 0..1
  sound: boolean;          // UI blips on/off
};

let state: State = { active: 0, hovered: null, section: "hero", progress: 0, sound: false };
const listeners = new Set<() => void>();

export const getState = () => state;

export function setState(patch: Partial<State>) {
  let changed = false;
  for (const k in patch) {
    const key = k as keyof State;
    if (state[key] !== patch[key]) { changed = true; break; }
  }
  if (!changed) return;
  state = { ...state, ...patch };
  listeners.forEach((l) => l());
}

function subscribe(l: () => void) {
  listeners.add(l);
  return () => listeners.delete(l);
}

export function useStore<T>(selector: (s: State) => T): T {
  return useSyncExternalStore(subscribe, () => selector(state), () => selector(state));
}
