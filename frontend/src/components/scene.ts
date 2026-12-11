import * as THREE from "three";
import { OrbitControls } from "three/examples/jsm/controls/OrbitControls.js";
import { Line2 } from "three/examples/jsm/lines/Line2.js";
import { LineGeometry } from "three/examples/jsm/lines/LineGeometry.js";
import { LineMaterial } from "three/examples/jsm/lines/LineMaterial.js";

/** Body-fixed (x, y, z) km -> three.js (y up), in units of body radius. */
export const toScene = (p: number[], radiusKm: number) =>
  new THREE.Vector3(p[0] / radiusKm, p[2] / radiusKm, -p[1] / radiusKm);
export const llToScene = (lat: number, lon: number, r = 1) => {
  const a = (lat * Math.PI) / 180, o = (lon * Math.PI) / 180;
  return new THREE.Vector3(r * Math.cos(a) * Math.cos(o), r * Math.sin(a), -r * Math.cos(a) * Math.sin(o));
};

export class Stage {
  scene = new THREE.Scene();
  camera: THREE.PerspectiveCamera;
  renderer: THREE.WebGLRenderer;
  controls: OrbitControls;
  frame: ((dt: number) => void) | null = null;
  private groups = new Map<string, THREE.Group>();
  private raf = 0;
  private ro: ResizeObserver;
  private lineMats: LineMaterial[] = [];

  constructor(public el: HTMLElement, fov = 40) {
    this.renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true, preserveDrawingBuffer: true });
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio, 1.5));
    el.appendChild(this.renderer.domElement);
    this.camera = new THREE.PerspectiveCamera(fov, 1, 0.01, 500);
    this.controls = new OrbitControls(this.camera, this.renderer.domElement);
    this.controls.enableDamping = true;
    this.keyboard();
    this.ro = new ResizeObserver(() => this.resize());
    this.ro.observe(el);
    this.resize();
    let last = performance.now();
    const loop = (now: number) => {
      this.raf = requestAnimationFrame(loop);
      if (now - last < 30) return;                     // about 30 fps is plenty here
      this.frame?.(Math.min(0.1, (now - last) / 1000));
      last = now;
      this.controls.update();
      this.renderer.render(this.scene, this.camera);
    };
    this.raf = requestAnimationFrame(loop);
  }
  /** Wheel zooms only once the view has focus (otherwise the page scrolls); arrows rotate, +/- zoom, 0 resets. */
  private keyboard() {
    const dom = this.renderer.domElement;
    dom.tabIndex = 0;
    dom.setAttribute("role", "application");
    dom.setAttribute("aria-label", "3D view. Arrow keys rotate, plus and minus zoom, zero resets.");
    dom.title = "Drag to rotate. Click, then scroll to zoom. Arrows, +, - and 0 also work.";
    this.el.addEventListener("wheel", (e) => { if (document.activeElement !== dom && !e.ctrlKey) e.stopPropagation(); }, { capture: true });
    dom.addEventListener("pointerdown", () => dom.focus({ preventScroll: true }));
    dom.addEventListener("keydown", (e) => {
      const s = new THREE.Spherical().setFromVector3(this.camera.position.clone().sub(this.controls.target));
      if (e.key === "ArrowLeft") s.theta -= 0.12;
      else if (e.key === "ArrowRight") s.theta += 0.12;
      else if (e.key === "ArrowUp") s.phi -= 0.1;
      else if (e.key === "ArrowDown") s.phi += 0.1;
      else if (e.key === "+" || e.key === "=") s.radius *= 0.85;
      else if (e.key === "-") s.radius /= 0.85;
      else if (e.key === "0") { e.preventDefault(); this.home(); return; }
      else return;
      e.preventDefault();
      s.makeSafe();
      s.radius = Math.min(this.controls.maxDistance, Math.max(this.controls.minDistance, s.radius));
      this.camera.position.setFromSpherical(s).add(this.controls.target);
    });
  }
  private saved?: [THREE.Vector3, THREE.Vector3];
  view(position: THREE.Vector3, target = new THREE.Vector3()) {
    this.saved = [position.clone(), target.clone()];
    this.home();
  }
  home() {
    if (!this.saved) return;
    this.camera.position.copy(this.saved[0]);
    this.controls.target.copy(this.saved[1]);
  }
  resize() {
    const w = this.el.clientWidth || 10, h = this.el.clientHeight || 10;
    this.renderer.setSize(w, h);
    this.camera.aspect = w / h;
    this.camera.zoom = Math.min(1, Math.max(0.6, w / h / 1.35)); // keep the whole scene visible on narrow screens
    this.camera.updateProjectionMatrix();
    this.lineMats.forEach((m) => m.resolution.set(w, h));
  }
  group(key: string) {
    let g = this.groups.get(key);
    if (!g) { g = new THREE.Group(); this.groups.set(key, g); this.scene.add(g); }
    return g;
  }
  clear(key: string) {
    const g = this.group(key);
    g.traverse((o: any) => {
      if (o !== g) { o.geometry?.dispose(); if (o.material) { this.lineMats = this.lineMats.filter((m) => m !== o.material); o.material.map?.dispose(); o.material.dispose(); } }
    });
    g.clear();
    return g;
  }
  line(g: THREE.Group, pts: THREE.Vector3[], color: string | number, width = 2, opacity = 1) {
    if (pts.length < 2) return;
    const geo = new LineGeometry();
    geo.setPositions(pts.flatMap((p) => [p.x, p.y, p.z]));
    const mat = new LineMaterial({ color: new THREE.Color(color).getHex(), linewidth: width, transparent: opacity < 1, opacity });
    mat.resolution.set(this.el.clientWidth, this.el.clientHeight);
    this.lineMats.push(mat);
    g.add(new Line2(geo, mat));
  }
  dot(g: THREE.Group, p: THREE.Vector3, color: string | number, r = 0.015) {
    const m = new THREE.Mesh(new THREE.SphereGeometry(r, 16, 12), new THREE.MeshBasicMaterial({ color }));
    m.position.copy(p);
    g.add(m);
    return m;
  }
  stars() {
    const n = 1800, a = new Float32Array(n * 3);
    let seed = 7;
    const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
    for (let i = 0; i < n; i++) {
      const z = rnd() * 2 - 1, t = rnd() * Math.PI * 2, s = Math.sqrt(1 - z * z);
      a.set([90 * s * Math.cos(t), 90 * z, 90 * s * Math.sin(t)], i * 3);
    }
    const geo = new THREE.BufferGeometry();
    geo.setAttribute("position", new THREE.BufferAttribute(a, 3));
    this.scene.add(new THREE.Points(geo, new THREE.PointsMaterial({ color: 0x66758c, size: 1, sizeAttenuation: false })));
  }
  dispose() {
    cancelAnimationFrame(this.raf);
    this.ro.disconnect();
    this.controls.dispose();
    this.scene.traverse((o: any) => { o.geometry?.dispose(); o.material?.map?.dispose(); o.material?.dispose?.(); });
    this.renderer.dispose();
    this.renderer.forceContextLoss();
    this.renderer.domElement.remove();
  }
}

export function body(stage: Stage, texture: string, lit: boolean) {
  const map = new THREE.TextureLoader().load(texture);
  map.colorSpace = THREE.SRGBColorSpace;
  map.anisotropy = 4;
  const geo = new THREE.SphereGeometry(1, 96, 64);
  const mat = lit ? new THREE.MeshLambertMaterial({ map }) : new THREE.MeshBasicMaterial({ map, color: 0xa8b4c4 });
  const mesh = new THREE.Mesh(geo, mat);
  stage.scene.add(mesh);
  if (lit) {
    stage.scene.add(new THREE.AmbientLight(0xffffff, 1.5));
    const sun = new THREE.DirectionalLight(0xffffff, 1.2);
    sun.position.set(3, 1, 2);
    stage.scene.add(sun);
  }
  const grid: THREE.Vector3[][] = [];
  for (let lat = -60; lat <= 60; lat += 30) grid.push(Array.from({ length: 121 }, (_, i) => llToScene(lat, -180 + i * 3, 1.002)));
  for (let lon = -180; lon < 180; lon += 30) grid.push(Array.from({ length: 61 }, (_, i) => llToScene(-90 + i * 3, lon, 1.002)));
  for (const pts of grid) {
    const g = new THREE.BufferGeometry().setFromPoints(pts);
    stage.scene.add(new THREE.Line(g, new THREE.LineBasicMaterial({ color: 0x8fb4d8, transparent: true, opacity: 0.13 })));
  }
  return mesh;
}
