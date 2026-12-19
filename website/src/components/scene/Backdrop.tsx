"use client";
// Spatial backdrop: infinite fading grid floor, guide rings around the display cylinder, dust.
import { Grid, Sparkles } from "@react-three/drei";
import { PANEL_H, RADIUS } from "./FeedCylinder";

export default function Backdrop() {
  const y = PANEL_H / 2 + 0.42;
  return (
    <>
      <Grid
        position={[0, -2.6, 0]}
        args={[80, 80]}
        cellSize={0.7}
        cellThickness={0.6}
        cellColor="#0b3640"
        sectionSize={3.5}
        sectionThickness={1.1}
        sectionColor="#1592a6"
        fadeDistance={42}
        fadeStrength={1.8}
        infiniteGrid
      />
      {[y, -y].map((yy) => (
        <mesh key={yy} position={[0, yy, 0]} rotation={[Math.PI / 2, 0, 0]}>
          <torusGeometry args={[RADIUS + 0.05, 0.01, 6, 220]} />
          <meshBasicMaterial color={[0.25, 1.4, 1.6]} toneMapped={false} />
        </mesh>
      ))}
      <Sparkles count={180} scale={[30, 12, 30]} size={1.6} speed={0.22} opacity={0.55} color="#67e8f9" />
    </>
  );
}
