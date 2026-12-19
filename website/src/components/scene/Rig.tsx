"use client";
// Camera controls:
//   - a camera "shot" per section (smooth dolly between them)
//   - mouse parallax + inertia tilt of the whole installation
//   - drag to orbit (mouse): yaw/pitch with momentum, eases back to the section shot on release
import { useEffect, useRef, type ReactNode } from "react";
import * as THREE from "three";
import { useFrame } from "@react-three/fiber";
import { getState, type Section } from "@/lib/store";

const SHOTS: Record<Section, { pos: [number, number, number]; look: [number, number, number] }> = {
  hero:     { pos: [-5.0, 1.9, 17.5], look: [-5.0, 0.1, 0] },   // ring in the right half, copy on the left
  feeds:    { pos: [0, 0.7, 14.8], look: [0, 0.15, 0] },
  pipeline: { pos: [6, 6.5, 16], look: [0, -0.5, 0] },
  results:  { pos: [-5, 10, 15], look: [0, -1, 0] },
  launch:   { pos: [-7.5, 3.2, 23], look: [-7.5, 0.2, 0] },     // small ring on the right, copy on the left
};

/** drag state - panels ignore the click that ends a drag */
export const orbit = { dragging: false, moved: false };

const UP = new THREE.Vector3(0, 1, 0);

export default function Rig({ children }: { children: ReactNode }) {
  const tilt = useRef<THREE.Group>(null!);
  const look = useRef(new THREE.Vector3(0, 0.2, 0));
  const v = useRef({ desired: new THREE.Vector3(), target: new THREE.Vector3(), off: new THREE.Vector3(), axis: new THREE.Vector3() });
  const o = useRef({ yaw: 0, pitch: 0, vYaw: 0, vPitch: 0, lastX: 0, lastY: 0, startX: 0, startY: 0 });

  useEffect(() => {
    const down = (e: PointerEvent) => {
      if (e.pointerType !== "mouse" || e.button !== 0) return;          // touch keeps native scrolling
      if ((e.target as HTMLElement).closest("[data-ui], a, button, input")) return;
      orbit.dragging = true;
      orbit.moved = false;
      Object.assign(o.current, { lastX: e.clientX, lastY: e.clientY, startX: e.clientX, startY: e.clientY, vYaw: 0, vPitch: 0 });
      document.body.style.cursor = "grabbing";
      document.body.style.userSelect = "none";
    };
    const move = (e: PointerEvent) => {
      if (!orbit.dragging) return;
      const s = o.current;
      const dx = e.clientX - s.lastX, dy = e.clientY - s.lastY;
      s.lastX = e.clientX; s.lastY = e.clientY;
      if (Math.hypot(e.clientX - s.startX, e.clientY - s.startY) > 5) orbit.moved = true;
      s.vYaw = -dx * 0.0042;
      s.vPitch = dy * 0.0032;
      s.yaw += s.vYaw;
      s.pitch = THREE.MathUtils.clamp(s.pitch + s.vPitch, -0.32, 0.5);
    };
    const up = () => {
      if (!orbit.dragging) return;
      orbit.dragging = false;
      document.body.style.cursor = "";
      document.body.style.userSelect = "";
      setTimeout(() => { orbit.moved = false; }, 0);   // the click handler runs first and can still see it
    };
    window.addEventListener("pointerdown", down);
    window.addEventListener("pointermove", move);
    window.addEventListener("pointerup", up);
    return () => {
      window.removeEventListener("pointerdown", down);
      window.removeEventListener("pointermove", move);
      window.removeEventListener("pointerup", up);
    };
  }, []);

  useFrame((state, dt) => {
    const { section } = getState();
    const shot = SHOTS[section];
    const narrow = state.size.width < 760;
    const s = o.current;
    const { desired, target, off, axis } = v.current;

    // momentum after release, then a soft spring back to the composed shot
    if (!orbit.dragging) {
      s.yaw += s.vYaw;
      s.pitch = THREE.MathUtils.clamp(s.pitch + s.vPitch, -0.32, 0.5);
      const f = Math.exp(-5 * dt);
      s.vYaw *= f; s.vPitch *= f;
      const back = Math.exp(-0.9 * dt);
      s.yaw *= back; s.pitch *= back;
    }

    // phones: copy fills the lower screen, so aim low and let the ring float in the top third
    const lookY = narrow && (section === "hero" || section === "launch") ? -2.6 : shot.look[1];
    target.set(narrow ? 0 : shot.look[0], lookY, shot.look[2]);
    desired.set(
      (narrow ? 0 : shot.pos[0]) + state.pointer.x * 0.9,
      shot.pos[1] + state.pointer.y * 0.5,
      shot.pos[2] * (narrow ? 1.55 : 1),
    );
    // orbit: rotate the camera offset around the look-at point (yaw about Y, pitch about the right axis)
    off.subVectors(desired, target).applyAxisAngle(UP, s.yaw);
    axis.crossVectors(off, UP).normalize();
    off.applyAxisAngle(axis, s.pitch);
    desired.addVectors(target, off);

    state.camera.position.lerp(desired, 1 - Math.exp(-(orbit.dragging ? 7 : 1.6) * dt));
    look.current.lerp(target, 1 - Math.exp(-1.6 * dt));
    state.camera.lookAt(look.current);

    // inertia tilt of the whole installation toward the pointer
    const g = tilt.current;
    const kt = 1 - Math.exp(-2.4 * dt);
    g.rotation.x += (-state.pointer.y * 0.07 - g.rotation.x) * kt;
    g.rotation.z += (state.pointer.x * 0.035 - g.rotation.z) * kt;
  });

  return <group ref={tilt}>{children}</group>;
}
