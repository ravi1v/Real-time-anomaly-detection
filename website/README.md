# SENTINEL // Public Safety Surveillance — website + live console

Immersive 3D landing page **and** the live operator console, in one dark cyber-HUD design.
The console talks to the Python detection API in `../server.py`, which also serves this site.

## Stack
Next.js 14 (App Router) · React 18 · React Three Fiber + drei · @react-three/postprocessing ·
GSAP ScrollTrigger · Lenis · Tailwind CSS · TypeScript

## Run
```bash
npm install
npm run build          # static export -> out/   (served by ../server.py)
cd .. && python server.py      # http://localhost:8000  and  http://localhost:8000/console/
```
Development with hot reload: run `python server.py --no-browser`, then in `website/`
`set NEXT_PUBLIC_API_URL=http://localhost:8000 && npm run dev` (Windows) and open http://localhost:3000.
`npm run data` re-exports results + detection frames from the Python project.

## What is on the page
| Section | Content |
|---|---|
| Hero | headline, live status badges, real benchmark numbers; ring of monitors drifting on the right |
| Feeds (pinned) | scroll / click a monitor / ← → keys step through 12 channels; the ring turns to the active feed, the glass card decodes its label, severity, alert time, NodeMCU channel, source clip |
| Pipeline | camera → BiGRU → CLIP scene recogniser → fire detector → alerts |
| Results | old vs new on 45 YouTube CCTV videos, anomaly detection per crime type, BiGRU metrics |
| Console section | link to the live console |

### `/console/` - live operator console
| Tab | Content |
|---|---|
| Live monitor | source (video file / webcam / screen / IP camera), start/stop, MJPEG stream with HUD overlay and alarm banner, status + score gauge + confirmation dots, CLIP scene bars, BiGRU bars, session alert feed (with sound), channel log, manual test alerts |
| Analyse video | pick or upload a clip, optional real alerts, progress, score timeline + scene chart (hover tooltips), event cards with snapshots |
| Alert log | every alert with snapshot (lightbox), filter by type, mark REAL / FALSE, precision |
| Settings | location, channels, Gmail, recipients, SMS (Twilio / Fast2SMS, numbers, keys), NodeMCU, model, thresholds, CLIP, fire detector, test e-mail / SMS / buzzer / popup |

## Structure
```
src/
  app/                 layout (fonts, metadata), page, globals.css (glass, micro type, scanlines)
  components/
    Home.tsx           page composition; WebGL loaded client-side only
    SmoothScroll.tsx   Lenis driven by the GSAP ticker (shared clock with ScrollTrigger)
    scene/
      Experience.tsx   fixed <Canvas>, fog, events sourced from document.body (panels hoverable through the HUD)
      Lighting.tsx     procedural Lightformer environment (reflections, no HDR download), key spot, magenta rim, fill
      FeedCylinder.tsx curved panoramic display: 12 monitors with lit metal bezels + rails, shortest-path rotation
                       to the active feed, 3D coordinate marker (channel / heading / radius / audio level)
      panelMaterial.ts GLSL monitor shader: scanlines, RGB split + glitch on hover, severity frame + corner brackets
      Core.tsx         wireframe sensor core + point light in the focused feed's severity colour, pulses with audio
      Backdrop.tsx     infinite fading grid, guide rings, dust
      Rig.tsx          camera controls: shot per section, pointer parallax + inertia tilt, drag-to-orbit with momentum
      Effects.tsx      Bloom, ChromaticAberration, Noise (grain), Vignette - bloom/aberration swell with the audio
    hud/               NavBar (glass header, live audio equaliser toggle), HudFrame (corners, coordinates, REC clock, scroll gauge)
    sections/          Hero, Feeds (pinned ScrollTrigger), Pipeline, Results, Launch
    console/           ConsoleApp (header, tabs), LiveTab, AnalyseTab, AlertsTab, SettingsTab, LineChart, ui
    ui/primitives.tsx  HudButton (sweep + blip), SeverityBadge, Scramble (text decode)
  lib/
    store.ts           tiny global store (React subscribe + per-frame getState in the render loop)
    data.ts            typed access to public/data/site.json
    api.ts             typed client for the Python API (/api/live/*, /api/analyse, /api/alerts, /api/settings)
    audio.ts           Web Audio engine: ambient drone + UI blips through an AnalyserNode -> getLevel() / getBands()
    nav.ts, useSection.ts
public/
  data/site.json       exported results (scripts/export_data.py)
  feeds/*.jpg          frame at the moment each alert type fired in the benchmark videos
```

## Interaction
- **Scroll** through the sections; in Feeds each scroll step is one channel.
- **Click** a monitor or a channel in the list; **← →** keys switch channel.
- **Drag** (mouse) anywhere on the scene to orbit; it glides with momentum and eases back to the composed shot.
- **AUDIO** toggle: ambient drone + interface blips. Audio-reactive: bloom, chromatic aberration, monitor frames,
  core light, the header equaliser and the hover glow on cards/buttons (CSS variable `--level`) follow the sound.

## Notes
- Accessibility: respects `prefers-reduced-motion` (no smooth scroll, no scramble/scan animation); sound is opt-in.
- Performance: DPR capped at 1.75 with `AdaptiveDpr`, no MSAA (post-processing handles edges), 12 textures of 768×432.
- The feed images are frames from public YouTube CCTV clips used for testing; credit links are on each feed card.
