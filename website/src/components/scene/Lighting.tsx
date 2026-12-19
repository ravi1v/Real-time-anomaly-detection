"use client";
// Scene lighting for the physically based parts (metal bezels, rails, floor reflections).
//   - procedural environment built from Lightformers (no HDR download) for reflections
//   - key spotlight from above-front, magenta rim from behind, cool fill
//   (the severity-coloured core light lives in Core.tsx)
import { Environment, Lightformer } from "@react-three/drei";

export default function Lighting() {
  return (
    <>
      <Environment resolution={256} frames={1}>
        <Lightformer form="rect" intensity={2.2} color="#22d3ee" position={[0, 6, -12]} scale={[24, 2.5, 1]} />
        <Lightformer form="rect" intensity={1.4} color="#ff3bd5" position={[-12, 2, 0]} rotation-y={Math.PI / 2} scale={[14, 2, 1]} />
        <Lightformer form="rect" intensity={1.0} color="#ffffff" position={[12, 3, 4]} rotation-y={-Math.PI / 2} scale={[10, 1.2, 1]} />
        <Lightformer form="ring" intensity={1.6} color="#e0f7ff" position={[0, 12, 0]} rotation-x={Math.PI / 2} scale={5} />
      </Environment>

      <ambientLight intensity={0.18} />
      <spotLight position={[0, 11, 9]} angle={0.55} penumbra={1} intensity={220} distance={40} decay={2} color="#bdefff" />
      <directionalLight position={[-7, 5, -9]} intensity={1.4} color="#ff3bd5" />
      <directionalLight position={[8, 2, 6]} intensity={0.35} color="#7dd3fc" />
    </>
  );
}
