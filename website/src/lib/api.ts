"use client";
// Client for the Python API (server.py). Same origin when served by `python server.py`;
// for `npm run dev` set NEXT_PUBLIC_API_URL=http://localhost:8000.
export const API = process.env.NEXT_PUBLIC_API_URL ?? "";

export type Severity = "CRITICAL" | "HIGH" | "MEDIUM" | "LOW";

export type LiveEvent = { time: string; videoTime: number; event: string; detail: string; severity: Severity };

export type LiveState = {
  status: string; score: number; hits: number; confirmHits: number; buffer: number; sequenceLen: number;
  bigru: Record<string, number> | null; scene: { name: string; p: number }[];
  fire: boolean; fireRatio: number; alarm: boolean; event: string; severity: Severity | null;
  anomalyCount: number; fireCount: number;
};

export type LiveInfo = {
  running: boolean; phase: string; error?: string | null; source?: string; videoTime?: number; procFps?: number;
  state: Partial<LiveState>; events: LiveEvent[]; channels?: string[];
};

export type VideoGroup = { group: string; items: { path: string; label: string }[] };

export type TimelineRow = { time_s: number; abnormal_score: number; predicted: string; scene_top?: string } & Record<string, number | string | boolean>;

export type AnalysisJob = {
  id: string; status: "running" | "done" | "error"; progress: number; video: string; error?: string;
  timeline?: TimelineRow[]; events?: { time_s: number; event: string; detail: string; severity: Severity; snapshot: string }[];
  info?: { fps: number; frames: number; duration_s: number; runtime_s: number }; classNames?: string[];
};

export type AlertRow = {
  id: number; timestamp: string; event: string; detail: string; source: string; verified: "" | "REAL" | "FALSE";
  snapshot: string; severity: Severity;
};

export type Settings = {
  camera_location: string; email_enabled: boolean; hardware_enabled: boolean; popup_enabled: boolean;
  sender_email: string; sender_password: string; has_password: boolean; recipients: string[]; esp_ip: string;
  sms_enabled: boolean; sms_provider: "twilio" | "fast2sms"; sms_numbers: string[];
  twilio_sid: string; twilio_token: string; twilio_from: string; has_twilio_token: boolean;
  fast2sms_key: string; has_fast2sms_key: boolean;
  telegram_enabled: boolean; telegram_token: string; has_telegram_token: boolean; telegram_chat_ids: string[];
  model: string; threshold: number; confirm_window: number; confirm_hits: number; cooldown_s: number;
  clip_enabled: boolean; clip_threshold: number; fire_enabled: boolean; fire_pixel_ratio: number;
  fire_frames_needed: number; fire_flicker_min: number; models_available: string[];
};

async function req<T>(path: string, init?: RequestInit): Promise<T> {
  const r = await fetch(API + path, {
    ...init,
    headers: init?.body && !(init.body instanceof FormData) ? { "Content-Type": "application/json" } : undefined,
  });
  if (!r.ok) {
    let msg = `${r.status}`;
    try { msg = (await r.json()).detail ?? msg; } catch { /* not json */ }
    throw new Error(msg);
  }
  return r.json() as Promise<T>;
}

export const api = {
  status: () => req<{ models: string; model: string; clip: boolean; location: string; live: boolean }>("/api/status"),
  videos: () => req<VideoGroup[]>("/api/videos"),
  upload: (file: File) => { const f = new FormData(); f.append("file", file); return req<{ path: string }>("/api/upload", { method: "POST", body: f }); },
  liveStart: (kind: string, value: string) => req<LiveInfo>("/api/live/start", { method: "POST", body: JSON.stringify({ kind, value }) }),
  liveStop: () => req("/api/live/stop", { method: "POST" }),
  testAlert: (event: string) => req("/api/live/test-alert", { method: "POST", body: JSON.stringify({ event }) }),
  analyse: (path: string, sendAlerts: boolean) => req<{ id: string }>("/api/analyse", { method: "POST", body: JSON.stringify({ path, sendAlerts }) }),
  job: (id: string) => req<AnalysisJob>(`/api/analyse/${id}`),
  alerts: () => req<{ rows: AlertRow[]; total: number; real: number; false: number }>("/api/alerts"),
  verify: (id: number, verified: string) => req(`/api/alerts/${id}`, { method: "PATCH", body: JSON.stringify({ verified }) }),
  settings: () => req<Settings>("/api/settings"),
  saveSettings: (s: Partial<Settings>) => req("/api/settings", { method: "PUT", body: JSON.stringify(s) }),
  testChannel: (ch: "email" | "telegram" | "sms" | "hardware" | "popup") => req<{ log: string[] }>(`/api/test/${ch}`, { method: "POST" }),
  findHardware: () => req<{ found: string[]; esp_ip: string | null; networks: string[] }>("/api/hardware/find", { method: "POST" }),
  telegramConnect: () => req<{ bot: string; chats: { id: string; name: string }[]; chat_ids: string[] }>("/api/telegram/connect", { method: "POST" }),
  streamUrl: () => `${API}/api/live/stream`,
  eventsUrl: () => `${API}/api/live/events`,
};

export const SEV_COLOR: Record<string, string> = {
  CRITICAL: "#ff3b5c", HIGH: "#ffb020", MEDIUM: "#22d3ee", LOW: "#94a3b8",
};

export const EVENT_ICON: Record<string, string> = {
  Fire: "🔥", Explosion: "💥", RoadAccidents: "🚗", Anomaly: "⚠️", Fight: "🥊", Weapon: "🔫",
  MedicalEmergency: "🚑", Stampede: "🏃", Flood: "🌊", Vandalism: "🔨", Collapse: "🏚️", Normal: "✅",
};

export const pretty = (e: string) =>
  ({ RoadAccidents: "Road accident", MedicalEmergency: "Medical emergency" } as Record<string, string>)[e] ?? e;
