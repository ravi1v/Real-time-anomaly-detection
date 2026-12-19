# ================================================
# studio_ui.py - "studio product render" look for the web app
#
#   STUDIO_CSS : clean studio backdrop, raised cards with soft layered shadows,
#                polished buttons / metrics / tables (applied to every page)
#   hero_html(): interactive 3D CCTV camera (three.js) - PBR materials, studio
#                lighting with soft shadows, environment reflections, filmic tone
#                mapping, seamless background. The head pans like it is scanning.
# ================================================

STUDIO_CSS = """
<style>
/* ---------- seamless studio backdrop ---------- */
.stApp {
  background:
    radial-gradient(1200px 600px at 70% -10%, #ffffff 0%, rgba(255,255,255,0) 60%),
    linear-gradient(180deg, #f4f5f7 0%, #e9ecf0 100%);
}
[data-testid="stHeader"] { background: transparent; }
.block-container { padding-top: 2.2rem; max-width: 1280px; }

/* ---------- sidebar: frosted panel ---------- */
[data-testid="stSidebar"] {
  background: linear-gradient(180deg, rgba(255,255,255,.92), rgba(246,247,249,.92));
  border-right: 1px solid rgba(15,23,42,.06);
  box-shadow: 8px 0 32px rgba(15,23,42,.05);
}

/* ---------- headings ---------- */
h1, h2, h3 { letter-spacing: -0.02em; }
h1 { font-weight: 800; }

/* ---------- raised surfaces (soft studio shadows) ---------- */
[data-testid="stMetric"],
[data-testid="stExpander"] details,
[data-testid="stForm"],
[data-testid="stDataFrame"],
[data-testid="stVerticalBlockBorderWrapper"]:has(> div > [data-testid="stVerticalBlock"]) {
  background: linear-gradient(180deg, #ffffff 0%, #fbfbfc 100%);
  border: 1px solid rgba(15,23,42,.07) !important;
  border-radius: 16px !important;
  box-shadow: 0 1px 2px rgba(16,24,40,.05), 0 10px 28px -8px rgba(16,24,40,.12);
}
[data-testid="stMetric"] { padding: 14px 18px; }
[data-testid="stMetricValue"] { font-weight: 750; letter-spacing: -0.02em; }
[data-testid="stForm"] { padding: 22px 24px; }

/* ---------- images / video frames: rounded with depth ---------- */
[data-testid="stImage"] img {
  border-radius: 14px;
  box-shadow: 0 2px 6px rgba(16,24,40,.08), 0 18px 40px -12px rgba(16,24,40,.25);
}

/* ---------- buttons: tactile, slightly raised ---------- */
.stButton > button, .stDownloadButton > button, [data-testid="stFormSubmitButton"] > button {
  border-radius: 12px;
  border: 1px solid rgba(15,23,42,.10);
  background: linear-gradient(180deg, #ffffff, #f2f4f7);
  box-shadow: 0 1px 0 rgba(255,255,255,.9) inset, 0 2px 6px rgba(16,24,40,.08);
  transition: transform .12s ease, box-shadow .12s ease;
  font-weight: 600;
}
.stButton > button:hover, .stDownloadButton > button:hover {
  transform: translateY(-1px);
  box-shadow: 0 1px 0 rgba(255,255,255,.9) inset, 0 8px 18px -6px rgba(16,24,40,.22);
}
.stButton > button[kind="primary"], [data-testid="stFormSubmitButton"] > button[kind="primaryFormSubmit"] {
  background: linear-gradient(180deg, #2f6fe0, #1b52b8);
  color: #fff; border: 1px solid #184aa6;
  box-shadow: 0 1px 0 rgba(255,255,255,.25) inset, 0 8px 20px -6px rgba(31,95,209,.55);
}

/* ---------- custom cards used on the Overview page ---------- */
.sx-grid { display: grid; gap: 14px; grid-template-columns: repeat(auto-fill, minmax(210px, 1fr)); }
.sx-card {
  background: linear-gradient(180deg, #ffffff 0%, #fafbfc 100%);
  border: 1px solid rgba(15,23,42,.07); border-radius: 16px; padding: 16px 18px;
  box-shadow: 0 1px 2px rgba(16,24,40,.05), 0 10px 28px -8px rgba(16,24,40,.12);
  transition: transform .15s ease, box-shadow .15s ease;
}
.sx-card:hover { transform: translateY(-2px);
  box-shadow: 0 2px 4px rgba(16,24,40,.06), 0 18px 36px -10px rgba(16,24,40,.20); }
.sx-ico { font-size: 26px; line-height: 1; width: 46px; height: 46px; display: grid; place-items: center;
  border-radius: 12px; background: linear-gradient(180deg, #f6f7f9, #e9ecf1);
  box-shadow: 0 1px 0 #fff inset, 0 4px 10px -4px rgba(16,24,40,.25); margin-bottom: 10px; }
.sx-title { font-weight: 700; font-size: 15px; color: #15171c; margin-bottom: 4px; }
.sx-text { font-size: 13px; color: #5b616e; line-height: 1.45; }
.sx-tag { display: inline-block; margin-top: 8px; font-size: 11px; font-weight: 700; letter-spacing: .04em;
  padding: 3px 8px; border-radius: 999px; background: #eef3fd; color: #1f5fd1; }
.sx-tag.crit { background: #fdecec; color: #b42323; }
.sx-tag.high { background: #fff4e5; color: #a65c00; }
.sx-grid.steps { grid-template-columns: repeat(5, minmax(0, 1fr)); }
@media (max-width: 1100px) { .sx-grid.steps { grid-template-columns: repeat(auto-fill, minmax(200px, 1fr)); } }
.sx-step { font-size: 12px; font-weight: 800; color: #1f5fd1; letter-spacing: .08em; text-transform: uppercase; }
.sx-section { font-size: 22px; font-weight: 800; letter-spacing: -0.02em; margin: 26px 0 12px; color: #15171c; }
</style>
"""


def hero_html(stats):
    """stats: list of (value, label) shown under the headline."""
    tiles = "".join(f'<div class="stat"><div class="v">{v}</div><div class="l">{l}</div></div>'
                    for v, l in stats)
    return HERO_TEMPLATE.replace("{{STATS}}", tiles)


HERO_TEMPLATE = r"""
<!doctype html>
<html><head><meta charset="utf-8">
<style>
  * { box-sizing: border-box; }
  html, body { margin: 0; height: 100%; font-family: "Segoe UI", Inter, system-ui, -apple-system, sans-serif;
               color: #15171c; background: transparent; overflow: hidden; }
  .hero { position: relative; height: 100%; border-radius: 22px; overflow: hidden;
          background: radial-gradient(900px 520px at 68% 38%, #ffffff 0%, #f1f3f6 45%, #dfe3e9 100%);
          border: 1px solid rgba(15,23,42,.07);
          box-shadow: 0 1px 2px rgba(16,24,40,.05), 0 24px 60px -18px rgba(16,24,40,.28); }
  #stage { position: absolute; top: 0; bottom: 0; right: 0; left: 50%; }   /* model has its own area */
  .copy { position: absolute; left: 44px; top: 50%; transform: translateY(-50%); width: min(480px, 46%); z-index: 2; }
  .chip { display: inline-flex; align-items: center; gap: 8px; font-size: 12px; font-weight: 700;
          letter-spacing: .06em; text-transform: uppercase; color: #1f5fd1; background: rgba(255,255,255,.8);
          border: 1px solid rgba(31,95,209,.18); padding: 6px 12px; border-radius: 999px;
          box-shadow: 0 4px 14px -6px rgba(31,95,209,.35); backdrop-filter: blur(6px); }
  .dot { width: 8px; height: 8px; border-radius: 50%; background: #e23b3b; box-shadow: 0 0 0 0 rgba(226,59,59,.6);
         animation: ping 1.6s infinite; }
  @keyframes ping { 0% { box-shadow: 0 0 0 0 rgba(226,59,59,.55); } 80%,100% { box-shadow: 0 0 0 10px rgba(226,59,59,0); } }
  h1 { font-size: 44px; line-height: 1.04; letter-spacing: -0.035em; margin: 16px 0 12px; font-weight: 800; }
  h1 span { background: linear-gradient(90deg, #1f5fd1, #6a3fd6); -webkit-background-clip: text; background-clip: text; color: transparent; }
  p { font-size: 15.5px; line-height: 1.55; color: #4b5260; margin: 0 0 22px; }
  .stats { display: flex; gap: 10px; flex-wrap: wrap; }
  .stat { background: rgba(255,255,255,.86); border: 1px solid rgba(15,23,42,.07); border-radius: 14px;
          padding: 9px 12px; min-width: 98px; backdrop-filter: blur(8px);
          box-shadow: 0 1px 2px rgba(16,24,40,.05), 0 10px 24px -10px rgba(16,24,40,.25); }
  .stat .v { font-size: 22px; font-weight: 800; letter-spacing: -0.02em; }
  .stat .l { font-size: 11.5px; color: #5b616e; margin-top: 2px; }
  .hint { position: absolute; right: 18px; bottom: 14px; font-size: 11.5px; color: #7a8190; z-index: 2;
          background: rgba(255,255,255,.7); padding: 4px 10px; border-radius: 999px; }
  #fallback { display: none; position: absolute; right: 8%; top: 50%; transform: translateY(-50%);
              font-size: 13px; color: #7a8190; z-index: 1; }
  @media (max-width: 760px) {
    .copy { left: 20px; right: 20px; width: auto; top: 22px; transform: none; }
    h1 { font-size: 30px; } p { font-size: 14px; } #stage { top: 52%; left: 0; }
  }
</style>
<script type="importmap">
{ "imports": { "three": "https://cdn.jsdelivr.net/npm/three@0.160.0/build/three.module.js",
               "three/addons/": "https://cdn.jsdelivr.net/npm/three@0.160.0/examples/jsm/" } }
</script>
</head>
<body>
<div class="hero">
  <div id="stage"></div>
  <div class="copy">
    <div class="chip"><span class="dot"></span>Live AI surveillance</div>
    <h1>Public Safety<br><span>Surveillance System</span></h1>
    <p>Real-time detection of anomaly activity, fire, road accidents and emergencies from CCTV -
       with instant e-mail, buzzer and desktop alerts.</p>
    <div class="stats">{{STATS}}</div>
  </div>
  <div id="fallback">3D preview needs an internet connection (three.js CDN).</div>
  <div class="hint">Drag to rotate</div>
</div>

<script type="module">
try {
  const THREE = await import("three");
  const { OrbitControls } = await import("three/addons/controls/OrbitControls.js");
  const { RoomEnvironment } = await import("three/addons/environments/RoomEnvironment.js");
  const { RoundedBoxGeometry } = await import("three/addons/geometries/RoundedBoxGeometry.js");

  const stage = document.getElementById("stage");
  const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.05;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.VSMShadowMap;           // blurred (soft) shadows
  stage.appendChild(renderer.domElement);

  const scene = new THREE.Scene();
  // studio reflections: neutral room environment, pre-filtered for PBR
  const pmrem = new THREE.PMREMGenerator(renderer);
  scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;

  const cam = new THREE.PerspectiveCamera(32, 1, 0.1, 100);
  const controls = new OrbitControls(cam, renderer.domElement);
  controls.enableDamping = true; controls.enablePan = false; controls.enableZoom = false;
  controls.minPolarAngle = 0.55; controls.maxPolarAngle = 1.45;

  // ---------- studio lights ----------
  scene.add(new THREE.HemisphereLight(0xffffff, 0xd9dde4, 0.35));
  const key = new THREE.DirectionalLight(0xffffff, 2.4);
  key.position.set(-2.6, 5.5, 3.4); key.castShadow = true;    // front-left: shadow falls back-right, inside the frame
  key.shadow.mapSize.set(1024, 1024); key.shadow.radius = 14; key.shadow.blurSamples = 20;
  key.shadow.bias = -0.0006;
  Object.assign(key.shadow.camera, { left: -2.5, right: 2.5, top: 2.5, bottom: -2.5, near: 1, far: 15 });
  scene.add(key);
  const fill = new THREE.DirectionalLight(0xe8efff, 0.7); fill.position.set(4, 2.5, 2.5); scene.add(fill);
  const rim = new THREE.DirectionalLight(0xffffff, 1.2); rim.position.set(-1, 3.5, -5); scene.add(rim);

  // ---------- PBR materials ----------
  const shell = new THREE.MeshPhysicalMaterial({ color: 0xf4f5f7, roughness: 0.3, metalness: 0,
                  clearcoat: 0.6, clearcoatRoughness: 0.22 });
  const shellMatte = new THREE.MeshPhysicalMaterial({ color: 0xe9ebef, roughness: 0.55, metalness: 0,
                  clearcoat: 0.2, clearcoatRoughness: 0.5 });
  const darkMetal = new THREE.MeshStandardMaterial({ color: 0x22262d, roughness: 0.3, metalness: 0.85 });
  const brushed = new THREE.MeshStandardMaterial({ color: 0xc4c9d1, roughness: 0.32, metalness: 1.0 });
  const rubber = new THREE.MeshStandardMaterial({ color: 0x1b1d21, roughness: 0.85, metalness: 0 });
  const glass = new THREE.MeshPhysicalMaterial({ color: 0x05070c, roughness: 0.04, metalness: 0,
                  clearcoat: 1, clearcoatRoughness: 0.02, iridescence: 0.9, iridescenceIOR: 1.6,
                  iridescenceThicknessRange: [180, 520], envMapIntensity: 1.6 });
  const irGlass = new THREE.MeshPhysicalMaterial({ color: 0x2a0b0b, roughness: 0.15, clearcoat: 1,
                  emissive: 0x3a0000, emissiveIntensity: 0.4 });
  const ledMat = new THREE.MeshStandardMaterial({ color: 0xff3b3b, emissive: 0xff2020, emissiveIntensity: 2 });

  const add = (geo, mat, parent, pos = [0, 0, 0], rot = [0, 0, 0]) => {
    const m = new THREE.Mesh(geo, mat);
    m.position.set(...pos); m.rotation.set(...rot);
    m.castShadow = true; m.receiveShadow = true; parent.add(m); return m;
  };

  // ---------- model ----------
  const model = new THREE.Group(); scene.add(model);

  // floor mount + neck (brushed aluminium)
  add(new THREE.CylinderGeometry(0.46, 0.5, 0.07, 96), brushed, model, [0, 0.035, 0]);
  add(new THREE.CylinderGeometry(0.42, 0.42, 0.012, 96), shellMatte, model, [0, 0.076, 0]);
  for (let i = 0; i < 4; i++) {           // screws
    const a = i * Math.PI / 2 + Math.PI / 4;
    add(new THREE.CylinderGeometry(0.03, 0.03, 0.02, 24), darkMetal, model, [Math.cos(a) * 0.33, 0.085, Math.sin(a) * 0.33]);
  }
  add(new THREE.CylinderGeometry(0.075, 0.09, 0.55, 48), shell, model, [0, 0.35, 0]);
  add(new THREE.SphereGeometry(0.115, 48, 32), darkMetal, model, [0, 0.66, 0]);      // ball joint

  // pan/tilt head
  const head = new THREE.Group(); head.position.set(0, 0.66, 0); model.add(head);
  const tilt = new THREE.Group(); tilt.rotation.x = 0.12; head.add(tilt);
  add(new THREE.CylinderGeometry(0.06, 0.07, 0.24, 32), shell, tilt, [0, 0.13, 0.02]);   // arm
  add(new RoundedBoxGeometry(0.58, 0.46, 1.45, 8, 0.14), shell, tilt, [0, 0.46, 0.12]);   // housing
  add(new RoundedBoxGeometry(0.68, 0.05, 1.62, 6, 0.024), shellMatte, tilt, [0, 0.715, 0.2]); // sun shield
  add(new RoundedBoxGeometry(0.06, 0.18, 1.35, 4, 0.02), shellMatte, tilt, [0.305, 0.62, 0.18]);
  add(new RoundedBoxGeometry(0.06, 0.18, 1.35, 4, 0.02), shellMatte, tilt, [-0.305, 0.62, 0.18]);
  // front face
  const front = new THREE.Group(); front.position.set(0, 0.46, 0.845); tilt.add(front);
  add(new THREE.CylinderGeometry(0.215, 0.215, 0.04, 96), darkMetal, front, [0, 0, 0], [Math.PI / 2, 0, 0]);
  add(new THREE.TorusGeometry(0.215, 0.012, 16, 96), brushed, front, [0, 0, 0.02]);
  add(new THREE.CylinderGeometry(0.115, 0.125, 0.06, 64), rubber, front, [0, 0, 0.03], [Math.PI / 2, 0, 0]);
  const lens = add(new THREE.SphereGeometry(0.1, 64, 32, 0, Math.PI * 2, 0, Math.PI / 2.6), glass, front,
                   [0, 0, 0.035], [Math.PI / 2, 0, 0]);
  add(new THREE.TorusGeometry(0.1, 0.008, 12, 64), brushed, front, [0, 0, 0.062]);
  for (let i = 0; i < 8; i++) {           // IR LED ring
    const a = i * Math.PI / 4;
    add(new THREE.SphereGeometry(0.018, 16, 12), irGlass, front, [Math.cos(a) * 0.165, Math.sin(a) * 0.165, 0.024]);
  }
  const led = add(new THREE.SphereGeometry(0.014, 16, 12), ledMat, tilt, [0.2, 0.62, 0.85]);
  led.castShadow = false;

  // cable along the floor
  const curve = new THREE.CatmullRomCurve3([
    new THREE.Vector3(0, 0.03, -0.42), new THREE.Vector3(0.1, 0.02, -0.9),
    new THREE.Vector3(0.55, 0.02, -1.35), new THREE.Vector3(1.4, 0.02, -1.55), new THREE.Vector3(2.6, 0.02, -1.6)]);
  add(new THREE.TubeGeometry(curve, 120, 0.022, 16, false), rubber, model);

  // shadow-catcher floor (seamless background shows through)
  const floor = new THREE.Mesh(new THREE.PlaneGeometry(30, 30), new THREE.ShadowMaterial({ opacity: 0.16 }));
  floor.rotation.x = -Math.PI / 2; floor.receiveShadow = true; scene.add(floor);
  // contact shadow under the base
  const blob = new THREE.Mesh(new THREE.CircleGeometry(0.75, 64), new THREE.MeshBasicMaterial({
      color: 0x0b1220, transparent: true, opacity: 0.18, depthWrite: false,
      alphaMap: (() => { const c = document.createElement("canvas"); c.width = c.height = 128;
        const g = c.getContext("2d"); const gr = g.createRadialGradient(64, 64, 8, 64, 64, 64);
        gr.addColorStop(0, "#fff"); gr.addColorStop(1, "#000"); g.fillStyle = gr; g.fillRect(0, 0, 128, 128);
        return new THREE.CanvasTexture(c); })() }));
  blob.rotation.x = -Math.PI / 2; blob.position.y = 0.002; scene.add(blob);

  // ---------- framing ----------
  function layout() {
    const w = stage.clientWidth, h = stage.clientHeight;
    renderer.setSize(w, h); cam.aspect = w / h; cam.updateProjectionMatrix();
    // keep the whole camera in frame whatever the stage shape: back off when the stage is tall/narrow
    const dist = 4.6 * Math.max(1, 1.25 / cam.aspect);
    model.position.set(-0.15, -0.12, 0);
    controls.target.set(0.05, 0.62, 0.15);
    const dir = new THREE.Vector3(0.6, 0.33, 0.73).normalize();
    cam.position.copy(controls.target).addScaledVector(dir, dist);
    controls.update();
  }
  layout(); window.addEventListener("resize", layout);

  // ---------- animation: scanning head, pulsing status LED ----------
  const clock = new THREE.Clock();
  (function tick() {
    const t = clock.getElapsedTime();
    head.rotation.y = 0.15 + Math.sin(t * 0.45) * 0.3;        // scans; lens stays in 3/4 view toward the viewer
    tilt.rotation.x = 0.12 + Math.sin(t * 0.3) * 0.03;
    ledMat.emissiveIntensity = 1.2 + Math.max(0, Math.sin(t * 4)) * 2.5;
    controls.update(); renderer.render(scene, cam); requestAnimationFrame(tick);
  })();
} catch (e) {
  console.error(e);
  document.getElementById("fallback").style.display = "block";
}
</script>
</body></html>
"""
