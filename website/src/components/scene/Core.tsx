"use client";
// Central "sensor core" inside the ring: wireframe shell, glowing nucleus and scanning rings.
// Its colour follows the severity of the feed facing the camera; it pulses with the audio level
// and carries a point light that tints the metal bezels.
import { useMemo, useRef } from "react";
import * as THREE from "three";
import { useFrame } from "@react-three/fiber";
import { feeds, SEVERITY_COLOR } from "@/lib/data";
import { getLevel } from "@/lib/audio";
import { facingIndex } from "./FeedCylinder";

export default function Core() {
  const shell = useRef<THREE.LineSegments>(null!);
  const nucleus = useRef<THREE.Mesh>(null!);
  const rings = useRef<THREE.Group>(null!);
  const light = useRef<THREE.PointLight>(null!);
  const color = useMemo(() => new THREE.Color(SEVERITY_COLOR[feeds[0].severity]), []);
  const target = useMemo(() => new THREE.Color(), []);

  const shellGeo = useMemo(() => new THREE.EdgesGeometry(new THREE.IcosahedronGeometry(1.6, 1)), []);
  const lineMat = useMemo(() => new THREE.LineBasicMaterial({ color, transparent: true, opacity: 0.55, toneMapped: false }), [color]);
  const glowMat = useMemo(() => new THREE.MeshBasicMaterial({ color, toneMapped: false }), [color]);
  const ringMat = useMemo(() => new THREE.MeshBasicMaterial({ color, transparent: true, opacity: 0.7, toneMapped: false }), [color]);

  useFrame((state, dt) => {
    const t = state.clock.elapsedTime;
    const level = getLevel();
    target.set(SEVERITY_COLOR[feeds[facingIndex].severity]);
    color.lerp(target, 1 - Math.exp(-3 * dt));
    lineMat.color.copy(color).multiplyScalar(1.4);
    glowMat.color.copy(color).multiplyScalar(1.6 + Math.sin(t * 3) * 0.4 + level * 3);
    ringMat.color.copy(color).multiplyScalar(2);
    shell.current.rotation.set(t * 0.12, t * 0.18, 0);
    nucleus.current.scale.setScalar(0.42 + Math.sin(t * 3) * 0.03 + level * 0.35);
    rings.current.rotation.y = t * 0.5 + level * 0.8;
    // the core lights the bezels/rails around it in the severity colour, brighter with the audio
    light.current.color.copy(color);
    light.current.intensity = 18 + Math.sin(t * 3) * 3 + level * 60;
  });

  return (
    <group position={[0, -0.1, 0]}>
      <pointLight ref={light} distance={16} decay={2} intensity={18} />
      <lineSegments ref={shell} geometry={shellGeo} material={lineMat} />
      <mesh ref={nucleus} material={glowMat}>
        <icosahedronGeometry args={[1, 3]} />
      </mesh>
      <group ref={rings}>
        <mesh rotation={[Math.PI / 2, 0, 0]} material={ringMat}>
          <torusGeometry args={[2.3, 0.012, 8, 160]} />
        </mesh>
        <mesh rotation={[Math.PI / 2.4, 0.4, 0]} material={ringMat}>
          <torusGeometry args={[2.6, 0.008, 8, 160, Math.PI * 1.3]} />
        </mesh>
      </group>
    </group>
  );
}
