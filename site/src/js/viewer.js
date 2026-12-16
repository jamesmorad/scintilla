// Interactive assembly viewer. Loads assets/scene.gltf.json (geometry) and assets/scene.json
// (labels, set-ups), both written by tools/build_scene.py.
import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { RoomEnvironment } from "three/addons/environments/RoomEnvironment.js";

const KIND_LABEL = {
  enclosure: "Enclosure", feedthrough: "Feedthrough", printed: "Printed part",
  crystal: "Scintillator", source: "Gamma source", pcb: "Circuit board", component: "Component", hardware: "Hardware",
};
const BOARD_LABEL = { module: "Detector module", breakout: "Bench breakout", led_board: "LED pulser" };

const VIEWS = {
  // camera position and target, box frame in mm (x along, y across, z up)
  // fit: radius (mm) to keep in frame; the position then only sets the viewing direction
  overview: { pos: [-95, -125, 175], target: [109, 69, 14], fit: 112 },
  top: { pos: [107, 68.3, 420], target: [107, 69.3, 0], fit: 122 },
  detector: { pos: [178, 22, 68], target: [113, 69, 24] },
};

const mm = (x, y, z) => new THREE.Vector3(x / 1000, z / 1000, -y / 1000);

export async function mount(root, { base = "assets/" } = {}) {
  const canvas = root.querySelector("canvas");
  const tip = root.querySelector("[data-tip]");
  const card = root.querySelector("[data-card]");
  const status = root.querySelector("[data-status]");

  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true });
  renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.05;
  renderer.outputColorSpace = THREE.SRGBColorSpace;

  const scene = new THREE.Scene();
  const pmrem = new THREE.PMREMGenerator(renderer);
  scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
  const key = new THREE.DirectionalLight(0xffffff, 1.2);
  key.position.set(-0.12, 1.0, 0.22);
  scene.add(key, new THREE.HemisphereLight(0xffffff, 0x8a8f99, 0.6));

  const camera = new THREE.PerspectiveCamera(32, 1, 0.002, 10);
  const controls = new OrbitControls(camera, canvas);
  controls.enableDamping = true;
  controls.dampingFactor = 0.08;
  controls.minDistance = 0.03;
  controls.maxDistance = 1.2;

  const [gltf, meta] = await Promise.all([
    fetch(base + "scene.gltf.json").then((r) => r.json()).then((j) => new GLTFLoader().parseAsync(JSON.stringify(j), "")),
    fetch(base + "scene.json").then((r) => r.json()),
  ]);
  const model = gltf.scene;
  scene.add(model);

  const byName = {};
  model.traverse((o) => {
    if (o.name) byName[o.name] = o;
    if (o.isMesh) {
      o.material = o.material.clone();
      if (o.material.transparent) o.material.depthWrite = false;
      o.userData.baseEmissive = o.material.emissive.clone();
    }
  });

  // ground shadow plane, kept subtle
  const shadow = new THREE.Mesh(
    new THREE.PlaneGeometry(0.6, 0.45),
    new THREE.ShadowMaterial({ opacity: 0.09 })
  );
  shadow.rotation.x = -Math.PI / 2;
  shadow.position.copy(mm(107, 69, -3.2));
  shadow.receiveShadow = true;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  key.castShadow = true;
  key.shadow.mapSize.set(2048, 2048);
  key.shadow.radius = 6;
  Object.assign(key.shadow.camera, { left: -0.25, right: 0.25, top: 0.25, bottom: -0.25, near: 0.01, far: 2 });
  key.target.position.copy(mm(107, 69, 0));
  scene.add(key.target, shadow);
  model.traverse((o) => { if (o.isMesh) o.castShadow = true; });

  // ------------------------------------------------------------------ state
  const state = { setup: "disc", lid: false, enclosure: true };
  function apply() {
    const s = meta.setups[state.setup];
    s.show.forEach((n) => byName[n] && (byName[n].visible = true));
    s.hide.forEach((n) => byName[n] && (byName[n].visible = false));
    if (byName.box_lid) byName.box_lid.visible = state.lid && state.enclosure;
    if (byName.box_body) byName.box_body.visible = state.enclosure;
    root.querySelectorAll("[data-setup]").forEach((b) => b.setAttribute("aria-pressed", b.dataset.setup === state.setup));
    root.querySelectorAll("[data-toggle]").forEach((b) => b.setAttribute("aria-pressed", !!state[b.dataset.toggle]));
    const sel = selected && infoFor(selected);
    if (selected && !isShown(selected)) select(null);
    else if (sel) showCard(sel);
  }
  root.querySelectorAll("[data-setup]").forEach((b) => b.addEventListener("click", () => { state.setup = b.dataset.setup; apply(); }));
  root.querySelectorAll("[data-toggle]").forEach((b) => b.addEventListener("click", () => { state[b.dataset.toggle] = !state[b.dataset.toggle]; apply(); }));
  root.querySelectorAll("[data-view]").forEach((b) => b.addEventListener("click", () => fly(b.dataset.view)));

  function isShown(o) {
    for (let p = o; p; p = p.parent) if (!p.visible) return false;
    return true;
  }

  // ------------------------------------------------------------------ camera
  let flight = null;
  function fly(name, instant = false) {
    const v = VIEWS[name];
    const to = { pos: mm(...v.pos), target: mm(...v.target) };
    if (v.fit) {
      resize();
      const half = THREE.MathUtils.degToRad(camera.fov / 2);
      const fov = Math.min(half, Math.atan(Math.tan(half) * camera.aspect));
      to.pos.sub(to.target).setLength(v.fit / 1000 / Math.sin(fov)).add(to.target);
    }
    if (instant) {
      camera.position.copy(to.pos); controls.target.copy(to.target); camera.lookAt(to.target);
      return;
    }
    flight = { t0: performance.now(), from: { pos: camera.position.clone(), target: controls.target.clone() }, to };
    root.querySelectorAll("[data-view]").forEach((b) => b.setAttribute("aria-pressed", b.dataset.view === name));
  }
  const ease = (t) => (t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2);

  // ------------------------------------------------------------------ picking
  const ray = new THREE.Raycaster();
  const ptr = new THREE.Vector2();
  let hovered = null, selected = null, downAt = null;

  function owner(o) {
    for (let p = o; p; p = p.parent) if (meta.nodes[p.name]) return p;
    return null;
  }
  function pick(ev) {
    const r = canvas.getBoundingClientRect();
    ptr.set(((ev.clientX - r.left) / r.width) * 2 - 1, -((ev.clientY - r.top) / r.height) * 2 + 1);
    ray.setFromCamera(ptr, camera);
    for (const h of ray.intersectObject(model, true)) {
      if (!isShown(h.object)) continue;
      const o = owner(h.object);
      if (o) return o;
    }
    return null;
  }
  function tint(o, on, strength) {
    o?.traverse((m) => {
      if (!m.isMesh) return;
      if (on) m.material.emissive.setRGB(0.12 * strength, 0.35 * strength, 0.2 * strength);
      else m.material.emissive.copy(m.userData.baseEmissive);
    });
  }
  function infoFor(o) {
    const n = meta.nodes[o.name];
    const lines = [];
    if (n.kind === "component") {
      const title = [n.label, n.value].filter(Boolean).join("  ");
      if (n.manufacturer || n.mpn) lines.push([n.manufacturer, n.mpn].filter(Boolean).join(" "));
      if (n.description) lines.push(n.description);
      lines.push(n.footprint);
      return { eyebrow: BOARD_LABEL[n.board], title, lines, dnp: n.dnp };
    }
    if (n.kind === "pcb") return { eyebrow: KIND_LABEL.pcb, title: BOARD_LABEL[n.board], lines: [`${meta.boards[n.board].components} placed parts`] };
    return { eyebrow: KIND_LABEL[n.kind], title: n.label, lines: [n.detail, n.stl].filter(Boolean) };
  }
  function showCard(info) {
    card.querySelector("[data-eyebrow]").textContent = info.eyebrow || "";
    card.querySelector("[data-title]").textContent = info.title;
    card.querySelector("[data-lines]").replaceChildren(...info.lines.map((l) => Object.assign(document.createElement("li"), { textContent: l })));
    card.querySelector("[data-dnp]").hidden = !info.dnp;
    card.hidden = false;
  }
  function select(o) {
    if (selected && selected !== hovered) tint(selected, false);
    selected = o;
    if (o) { tint(o, true, 1); showCard(infoFor(o)); } else card.hidden = true;
  }

  canvas.addEventListener("pointermove", (ev) => {
    if (ev.buttons) { tip.hidden = true; return; }
    const o = pick(ev);
    if (o !== hovered) {
      if (hovered && hovered !== selected) tint(hovered, false);
      hovered = o;
      if (o && o !== selected) tint(o, true, 0.6);
    }
    canvas.style.cursor = o ? "pointer" : "";
    if (o) {
      const n = meta.nodes[o.name];
      tip.textContent = n.kind === "component" ? `${n.label}  ${n.value || ""}` : (n.kind === "pcb" ? BOARD_LABEL[n.board] : n.label);
      const r = root.getBoundingClientRect();
      tip.style.transform = `translate(${ev.clientX - r.left + 14}px, ${ev.clientY - r.top + 14}px)`;
      tip.hidden = false;
    } else tip.hidden = true;
  });
  canvas.addEventListener("pointerleave", () => { tip.hidden = true; if (hovered && hovered !== selected) tint(hovered, false); hovered = null; });
  canvas.addEventListener("pointerdown", (ev) => { downAt = [ev.clientX, ev.clientY]; });
  canvas.addEventListener("pointerup", (ev) => {
    if (!downAt || Math.hypot(ev.clientX - downAt[0], ev.clientY - downAt[1]) > 4) return;
    select(pick(ev));
  });
  card.querySelector("[data-close]")?.addEventListener("click", () => select(null));
  addEventListener("keydown", (e) => { if (e.key === "Escape") select(null); });

  // ------------------------------------------------------------------ loop
  function resize() {
    const { clientWidth: w, clientHeight: h } = canvas;
    if (canvas.width !== Math.round(w * renderer.getPixelRatio()) || canvas.height !== Math.round(h * renderer.getPixelRatio())) {
      renderer.setSize(w, h, false);
      camera.aspect = w / h;
      camera.updateProjectionMatrix();
    }
  }
  let visible = true;
  new IntersectionObserver(([e]) => { visible = e.isIntersecting; }).observe(canvas);
  renderer.setAnimationLoop(() => {
    if (!visible) return;
    resize();
    if (flight) {
      const t = Math.min(1, (performance.now() - flight.t0) / 900), k = ease(t);
      camera.position.lerpVectors(flight.from.pos, flight.to.pos, k);
      controls.target.lerpVectors(flight.from.target, flight.to.target, k);
      if (t === 1) flight = null;
    }
    controls.update();
    renderer.render(scene, camera);
  });

  fly("overview", true);
  apply();
  status?.remove();
  root.dataset.ready = "";
}
