"use client";
import { useEffect } from "react";
import dynamic from "next/dynamic";
import { ScrollTrigger } from "gsap/ScrollTrigger";
import { getLevel } from "@/lib/audio";
import SmoothScroll from "./SmoothScroll";
import NavBar from "./hud/NavBar";
import HudFrame from "./hud/HudFrame";
import Hero from "./sections/Hero";
import Feeds from "./sections/Feeds";
import Pipeline from "./sections/Pipeline";
import Results from "./sections/Results";
import Launch from "./sections/Launch";

// WebGL only exists in the browser
const Experience = dynamic(() => import("./scene/Experience"), {
  ssr: false,
  loading: () => (
    <div className="fixed inset-0 grid place-items-center">
      <span className="micro animate-blink text-cyan">Initialising sensor grid…</span>
    </div>
  ),
});

/** publishes the audio level as the CSS variable --level (0..1) for audio-reactive HUD styles */
function useAudioLevelVar() {
  useEffect(() => {
    let id = 0;
    const root = document.documentElement;
    const tick = () => {
      root.style.setProperty("--level", getLevel().toFixed(3));
      id = requestAnimationFrame(tick);
    };
    id = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(id);
  }, []);
}

export default function Home() {
  useAudioLevelVar();
  // all sections have registered their triggers by now - measure once with the pin spacer in place
  useEffect(() => {
    const id = requestAnimationFrame(() => ScrollTrigger.refresh());
    return () => cancelAnimationFrame(id);
  }, []);

  return (
    <SmoothScroll>
      <Experience />
      <HudFrame />
      <NavBar />
      <main className="relative z-10">
        <Hero />
        <Feeds />
        <Pipeline />
        <Results />
        <Launch />
      </main>
    </SmoothScroll>
  );
}
