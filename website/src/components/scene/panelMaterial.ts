import * as THREE from "three";

// CCTV monitor shader for one feed panel.
//   focus : 0 = dimmed monochrome tinted with the severity colour, 1 = full colour
//   hover : RGB split + horizontal glitch bands
//   always: scanlines, severity-coloured frame + corner brackets (they bloom), vignette
//   uLevel: audio level - the frame glow pulses with the sound
const vertexShader = /* glsl */ `
  varying vec2 vUv;
  void main() {
    vUv = uv;
    gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
  }
`;

const fragmentShader = /* glsl */ `
  uniform sampler2D map;
  uniform float uTime;
  uniform float uFocus;
  uniform float uHover;
  uniform float uLevel;   // audio level 0..1
  uniform vec3 uTint;
  varying vec2 vUv;

  float hash(float n) { return fract(sin(n) * 43758.5453); }

  void main() {
    vec2 uv = vUv;

    // glitch: random horizontal bands jump sideways while hovered
    float band = floor(uv.y * 36.0 + floor(uTime * 14.0) * 3.0);
    float jump = step(0.93, hash(band)) * (hash(band + 7.0) - 0.5) * 0.06 * uHover;
    uv.x += jump;

    // RGB split
    float split = 0.0015 + 0.004 * uHover;
    vec3 col;
    col.r = texture2D(map, uv + vec2(split, 0.0)).r;
    col.g = texture2D(map, uv).g;
    col.b = texture2D(map, uv - vec2(split, 0.0)).b;

    // unfocused feeds: dim, monochrome, tinted by severity
    float focus = clamp(max(uFocus, uHover * 0.75), 0.0, 1.0);
    float lum = dot(col, vec3(0.299, 0.587, 0.114));
    vec3 mono = mix(vec3(lum), lum * (uTint * 1.3 + 0.2), 0.55) * 0.32;
    col = mix(mono, col * 1.05, focus);

    // CRT scanlines + slow rolling bar
    col *= 0.86 + 0.14 * sin(vUv.y * 720.0);
    col *= 0.94 + 0.06 * smoothstep(0.0, 0.08, abs(fract(vUv.y * 0.6 - uTime * 0.08) - 0.5));

    // vignette inside the monitor
    vec2 c = vUv - 0.5;
    col *= 1.0 - dot(c, c) * 1.25;

    // frame + corner brackets (bright -> bloom)
    vec2 e = min(vUv, 1.0 - vUv);
    float frame = 1.0 - smoothstep(0.0, 0.006, min(e.x, e.y * 1.78));
    float cx = step(e.x, 0.07), cy = step(e.y, 0.12);
    float corner = cx * cy * (1.0 - smoothstep(0.0, 0.016, min(e.x, e.y * 1.78)));
    float pulse = 1.0 + uLevel * 1.8;                       // frames breathe with the audio
    col += uTint * pulse * (frame * (0.35 + 1.4 * focus) + corner * (0.6 + 2.6 * focus));

    gl_FragColor = vec4(col, 1.0);
  }
`;

export function createPanelMaterial(map: THREE.Texture, tint: string) {
  return new THREE.ShaderMaterial({
    uniforms: {
      map: { value: map },
      uTime: { value: 0 },
      uFocus: { value: 0 },
      uHover: { value: 0 },
      uLevel: { value: 0 },
      uTint: { value: new THREE.Color(tint) },
    },
    vertexShader,
    fragmentShader,
    toneMapped: false,
  });
}
