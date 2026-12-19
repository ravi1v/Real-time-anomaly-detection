"use client";
// Curved panoramic display cylinder: one CCTV monitor per alert type, arranged in a ring.
// Idle sections: the ring drifts slowly. Feeds section: it turns (shortest path) to the active feed.
import { useMemo, useRef } from "react";
import * as THREE from "three";
import { useFrame, useThree, type ThreeEvent } from "@react-three/fiber";
import { Html, useTexture } from "@react-three/drei";
import { feeds, SEVERITY_COLOR } from "@/lib/data";
import { getState, setState } from "@/lib/store";
import { goToFeed } from "@/lib/nav";
import { blip, getLevel } from "@/lib/audio";
import { orbit } from "./Rig";
import { createPanelMaterial } from "./panelMaterial";

export const N = feeds.length;
export const STEP = (Math.PI * 2) / N;
export const RADIUS = 7.4;
const ARC = STEP * 0.84;
export const PANEL_H = (RADIUS * ARC * 9) / 16;

const damp = (a: number, b: number, lambda: number, dt: number) =>
  THREE.MathUtils.lerp(a, b, 1 - Math.exp(-lambda * dt));
const wrap = (a: number) => Math.atan2(Math.sin(a), Math.cos(a));

/** index of the panel currently facing the camera */
export let facingIndex = 0;

function isOverUi(e: ThreeEvent<PointerEvent | MouseEvent>) {
  const t = e.nativeEvent.target as HTMLElement | null;
  return !!t?.closest?.("[data-ui]");
}

export default function FeedCylinder() {
  const ring = useRef<THREE.Group>(null!);
  const idle = useRef(0);
  const prevSection = useRef(getState().section);
  const textures = useTexture(feeds.map((f) => f.image));

  const panelGeo = useMemo(
    () => new THREE.CylinderGeometry(RADIUS, RADIUS, PANEL_H, 48, 1, true, -ARC / 2, ARC), []);
  const stripGeo = useMemo(
    () => new THREE.CylinderGeometry(RADIUS + 0.01, RADIUS + 0.01, 0.035, 48, 1, true, -ARC / 2, ARC * 0.35), []);

  const materials = useMemo(
    () => textures.map((t, i) => {
      t.colorSpace = THREE.SRGBColorSpace;
      t.anisotropy = 8;
      return createPanelMaterial(t, SEVERITY_COLOR[feeds[i].severity]);
    }), [textures]);

  // lit hardware: brushed-metal bezel behind each monitor + top/bottom rails (react to the scene lights)
  const bezelGeo = useMemo(
    () => new THREE.CylinderGeometry(RADIUS - 0.05, RADIUS - 0.05, PANEL_H + 0.2, 48, 1, true, -ARC / 2 - 0.018, ARC + 0.036), []);
  const railGeo = useMemo(
    () => new THREE.CylinderGeometry(RADIUS + 0.03, RADIUS + 0.03, 0.045, 48, 1, true, -ARC / 2 - 0.02, ARC + 0.04), []);
  const bezelMat = useMemo(() => new THREE.MeshStandardMaterial({
    color: "#141a22", metalness: 0.92, roughness: 0.32, side: THREE.DoubleSide, envMapIntensity: 1.2 }), []);
  const railMat = useMemo(() => new THREE.MeshStandardMaterial({
    color: "#9aa7b6", metalness: 1, roughness: 0.22, envMapIntensity: 1.6 }), []);
  const marker = useRef<HTMLDivElement>(null);
  // events come from document.body, so <Html> would portal into the scrolling body by default -
  // mount it in the fixed canvas layer instead so it stays glued to the 3D scene
  const gl = useThree((st) => st.gl);
  const portal = useMemo(() => ({ current: gl.domElement.parentElement as HTMLElement }), [gl]);
  const shownIndex = useRef(-1);

  const stripMats = useMemo(
    () => feeds.map((f) => new THREE.MeshBasicMaterial({
      color: new THREE.Color(SEVERITY_COLOR[f.severity]).multiplyScalar(2.2), toneMapped: false })), []);

  useFrame((state, dt) => {
    const s = getState();
    const g = ring.current;
    if (s.section !== prevSection.current) {
      if (s.section !== "feeds") idle.current = g.rotation.y;      // continue drifting from here
      prevSection.current = s.section;
    }
    let target: number;
    if (s.section === "feeds") {
      target = -s.active * STEP;
    } else {
      idle.current -= dt * 0.06;
      target = idle.current;
    }
    g.rotation.y += wrap(target - g.rotation.y) * (1 - Math.exp(-3.2 * dt));

    facingIndex = ((Math.round(-g.rotation.y / STEP) % N) + N) % N;
    const t = state.clock.elapsedTime;
    const level = getLevel();
    materials.forEach((m, i) => {
      m.uniforms.uTime.value = t;
      m.uniforms.uLevel.value = level;
      m.uniforms.uFocus.value = damp(m.uniforms.uFocus.value, i === facingIndex ? 1 : 0, 5, dt);
      m.uniforms.uHover.value = damp(m.uniforms.uHover.value, s.hovered === i ? 1 : 0, 10, dt);
    });

    // technical coordinate marker above the focused monitor (DOM updated only when it changes)
    if (marker.current) {
      marker.current.style.opacity = s.section === "feeds" ? "1" : "0";   // only while scanning feeds
      const hdg = ((((-g.rotation.y * 180) / Math.PI) % 360) + 360) % 360;
      if (shownIndex.current !== facingIndex) {
        shownIndex.current = facingIndex;
        const f = feeds[facingIndex];
        marker.current.style.setProperty("--c", SEVERITY_COLOR[f.severity]);
        marker.current.querySelector("[data-ch]")!.textContent =
          `CH-${String(facingIndex + 1).padStart(2, "0")} // ${f.label.toUpperCase()}`;
      }
      marker.current.querySelector("[data-hdg]")!.textContent =
        `HDG ${hdg.toFixed(1).padStart(5, "0")}°  R ${RADIUS.toFixed(2)}m  LVL ${(level * 100).toFixed(0).padStart(2, "0")}`;
    }
  });

  return (
    <>
    <group ref={ring}>
      {feeds.map((f, i) => (
        <group key={f.id} rotation={[0, i * STEP, 0]}>
          <mesh
            geometry={panelGeo}
            material={materials[i]}
            onPointerOver={(e) => {
              if (isOverUi(e)) return;
              e.stopPropagation();
              setState({ hovered: i });
              document.body.style.cursor = "pointer";
              blip("hover");
            }}
            onPointerOut={() => {
              if (getState().hovered === i) setState({ hovered: null });
              document.body.style.cursor = "";
            }}
            onClick={(e) => {
              if (isOverUi(e) || orbit.moved) return;     // ignore the click that ends a drag
              e.stopPropagation();
              blip("select");
              goToFeed(i);
            }}
          />
          <mesh geometry={bezelGeo} material={bezelMat} />
          <mesh geometry={railGeo} material={railMat} position={[0, PANEL_H / 2 + 0.1, 0]} />
          <mesh geometry={railGeo} material={railMat} position={[0, -PANEL_H / 2 - 0.1, 0]} />
          {/* severity strip under the monitor (blooms) */}
          <mesh geometry={stripGeo} material={stripMats[i]} position={[0, -PANEL_H / 2 - 0.2, 0]} />
        </group>
      ))}
    </group>
    {/* coordinate marker - fixed in world space above whichever monitor faces the front */}
    <Html portal={portal} position={[0, PANEL_H / 2 + 0.6, RADIUS]} center zIndexRange={[5, 0]} style={{ pointerEvents: "none" }}>
        <div ref={marker} className="flex select-none flex-col items-center gap-1 whitespace-nowrap font-mono text-[10px] uppercase tracking-[0.2em] opacity-0 transition-opacity duration-500"
             style={{ color: "var(--c, #22d3ee)" }}>
          <span data-ch className="rounded-sm border px-2 py-0.5" style={{ borderColor: "currentColor", background: "rgba(5,7,10,.7)" }} />
          <span data-hdg className="text-slate-400" />
          <span className="h-3 w-px" style={{ background: "currentColor" }} />
        </div>
    </Html>
    </>
  );
}
