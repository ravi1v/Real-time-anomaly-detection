// Real project results, exported by scripts/export_data.py from the Python project.
import site from "../../public/data/site.json";

export type Severity = "CRITICAL" | "HIGH" | "MEDIUM" | "CLEAR";

export type Feed = {
  id: string;
  label: string;
  severity: Severity;
  code: number;
  description: string;
  alertAt: number;
  source: string;
  image: string;
};

export type BenchmarkRow = {
  system: string;
  videos: string;
  "incidents detected": string;
  "correct type": string;
  "normal videos with false alarm": string;
  "detection %": number;
  "correct type %": number;
  "false alarm %": number;
};

export type ActivityRow = {
  Activity: string;
  Videos: number;
  Alerted: number;
  "Detection %": number;
  "Time flagged %": number;
};

export const feeds = site.feeds as Feed[];
export const benchmark = site.benchmark as BenchmarkRow[];
export const activities = site.activities as ActivityRow[];
export const bigru = site.bigru;

export const SEVERITY_COLOR: Record<Severity, string> = {
  CRITICAL: "#ff3b5c",
  HIGH: "#ffb020",
  MEDIUM: "#22d3ee",
  CLEAR: "#a3ff5c",
};

export const newAll = benchmark.find((r) => r.videos === "all" && r.system.startsWith("New"))!;
export const oldAll = benchmark.find((r) => r.videos === "all" && r.system.startsWith("Old"))!;

export const CONSOLE_URL = "/console/";   // the live console is part of this site
