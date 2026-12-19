"use client";
// Post-processing: bloom on emissive frames, subtle chromatic aberration, film grain, vignette.
// Bloom and aberration react to the audio level when sound is on.
import { useMemo, useRef } from "react";
import { useFrame } from "@react-three/fiber";
import type { BloomEffect } from "postprocessing";
import { getLevel } from "@/lib/audio";
import * as THREE from "three";
import { Bloom, ChromaticAberration, EffectComposer, Noise, Vignette } from "@react-three/postprocessing";
import { BlendFunction } from "postprocessing";

export default function Effects() {
  const offset = useMemo(() => new THREE.Vector2(0.0011, 0.0009), []);
  const bloom = useRef<BloomEffect>(null);
  // audio-reactive: bloom and chromatic aberration swell with the sound level
  useFrame(() => {
    const l = getLevel();
    if (bloom.current) bloom.current.intensity = 1.15 + l * 1.6;
    offset.set(0.0011 + l * 0.0025, 0.0009 + l * 0.002);
  });
  return (
    <EffectComposer multisampling={0}>
      {/* library types the ref as the class, not the instance */}
      <Bloom ref={bloom as never} mipmapBlur luminanceThreshold={0.62} luminanceSmoothing={0.25} intensity={1.15} radius={0.72} />
      <ChromaticAberration offset={offset} radialModulation modulationOffset={0.3} />
      <Noise premultiply blendFunction={BlendFunction.SCREEN} opacity={0.32} />
      <Vignette eskil={false} offset={0.24} darkness={0.88} />
    </EffectComposer>
  );
}
