import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        void: "#05070a",
        panel: "rgba(12,16,22,0.55)",
        cyan: { DEFAULT: "#22d3ee", soft: "#67e8f9" },
        acid: "#d4ff3a",
        alert: "#ff3b5c",
        amber: "#ffb020",
        line: "rgba(148,163,184,0.16)",
      },
      fontFamily: {
        mono: ["var(--font-mono)", "ui-monospace", "monospace"],
        display: ["var(--font-display)", "system-ui", "sans-serif"],
      },
      letterSpacing: { hud: "0.22em" },
      keyframes: {
        blink: { "0%,100%": { opacity: "1" }, "50%": { opacity: "0.2" } },
        scan: { "0%": { transform: "translateY(-100%)" }, "100%": { transform: "translateY(100vh)" } },
      },
      animation: { blink: "blink 1.4s steps(2) infinite", scan: "scan 7s linear infinite" },
    },
  },
  plugins: [],
};
export default config;
