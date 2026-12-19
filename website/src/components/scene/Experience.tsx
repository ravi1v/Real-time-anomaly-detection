"use client";
// The fixed WebGL canvas behind the page. Events come from document.body so the 3D panels
// stay hoverable/clickable through the transparent parts of the HUD.
import { Suspense } from "react";
import { Canvas } from "@react-three/fiber";
import { AdaptiveDpr, Preload } from "@react-three/drei";
import FeedCylinder from "./FeedCylinder";
import Core from "./Core";
import Backdrop from "./Backdrop";
import Rig from "./Rig";
import Effects from "./Effects";
import Lighting from "./Lighting";

export default function Experience() {
  return (
    <div className="fixed inset-0 z-0" aria-hidden>
      <Canvas
        dpr={[1, 1.75]}
        camera={{ position: [-5.0, 1.9, 17.5], fov: 36, near: 0.1, far: 140 }}
        gl={{ antialias: false, powerPreference: "high-performance" }}
        eventSource={document.body}
        eventPrefix="client"
      >
        <color attach="background" args={["#05070a"]} />
        <fog attach="fog" args={["#05070a", 14, 40]} />
        <Suspense fallback={null}>
          <Lighting />
          <Rig>
            <FeedCylinder />
            <Core />
          </Rig>
          <Backdrop />
          <Effects />
          <Preload all />
        </Suspense>
        <AdaptiveDpr pixelated />
      </Canvas>
    </div>
  );
}
