import { forwardRef, useEffect, useImperativeHandle, useRef, useState } from "react";
import * as THREE from "three";
import { Stage, llToScene, toScene } from "./scene";
import { Craft, Mission, Track, colorOf } from "./AtlasTypes";

const RM = 1737.4;
const HOME = 4.1;

export type GlobeHandle = { flyTo: (lat: number, lon: number, dist?: number) => void; zoom: (factor: number) => void; home: (dist?: number) => void };
type Props = {
  missions: Mission[]; selected?: string; onSelect: (id: string) => void;
  pin?: { lat: number; lon: number; label: string } | null;
  craft?: Craft[] | null; clock: React.MutableRefObject<number>;
  onFar?: (count: number, one?: Mission) => void;
};

// Sharper imagery near the surface, when online: NASA Moon Trek, LRO WAC global mosaic (about 100 m/pixel).
const TILES = "https://trek.nasa.gov/tiles/Moon/EQ/LRO_WAC_Mosaic_Global_303ppd_v02/1.0.0/default/default028mm";

/** Lays map tiles over the globe around the point under the camera. Without a connection the base map stays. */
function tileLayer(scene: THREE.Scene) {
  const group = new THREE.Group();
  scene.add(group);
  const tiles = new Map<string, THREE.Mesh>();
  const loader = new THREE.TextureLoader();
  loader.setCrossOrigin("anonymous");
  let failures = 0;
  return (camera: THREE.Vector3) => {
    const dist = camera.length();
    group.visible = dist < 1.6;
    if (!group.visible || failures > 8) return;
    const z = dist < 1.12 ? 7 : dist < 1.25 ? 6 : dist < 1.4 ? 5 : 4;
    const deg = 180 / 2 ** z, n = camera.clone().normalize();
    const lat = Math.asin(n.y) * 180 / Math.PI, lon = Math.atan2(-n.z, n.x) * 180 / Math.PI;
    const reach = (dist - 1) * 28 + deg;
    const lonReach = Math.min(180, reach * 1.6 / Math.max(0.05, Math.cos((Math.min(89, Math.abs(lat) + reach / 2) * Math.PI) / 180)));
    const rows = 2 ** z, cols = 2 ** (z + 1);
    const r0 = Math.max(0, Math.floor((90 - lat - reach) / deg)), r1 = Math.min(rows - 1, Math.floor((90 - lat + reach) / deg));
    const c0 = Math.floor((lon + 180 - lonReach) / deg), c1 = Math.min(c0 + cols - 1, Math.floor((lon + 180 + lonReach) / deg));
    const want = new Set<string>();
    for (let r = r0; r <= r1; r++) for (let c = c0; c <= c1 && want.size < 90; c++) {
      const col = ((c % cols) + cols) % cols, key = `${z}/${r}/${col}`;
      want.add(key);
      if (tiles.has(key)) continue;
      const mat = new THREE.MeshBasicMaterial({ color: 0xffffff });
      const mesh = new THREE.Mesh(new THREE.SphereGeometry(1.0002 + z * 0.00002, 12, 12, (col * deg * Math.PI) / 180, (deg * Math.PI) / 180, (r * deg * Math.PI) / 180, (deg * Math.PI) / 180), mat);
      mesh.visible = false;
      tiles.set(key, mesh);
      group.add(mesh);
      loader.load(`${TILES}/${key}.jpg`, (t) => { t.colorSpace = THREE.SRGBColorSpace; mat.map = t; mat.needsUpdate = true; mesh.visible = true; }, undefined, () => { failures++; });
    }
    if (tiles.size > 160) for (const [key, mesh] of tiles) if (!want.has(key)) {
      group.remove(mesh); mesh.geometry.dispose();
      const m = mesh.material as THREE.MeshBasicMaterial; m.map?.dispose(); m.dispose();
      tiles.delete(key);
    }
  };
}

/** Moon-fixed position (km) at unix time t, Catmull-Rom between samples; null outside coverage. */
export function at(track: Track, t: number): number[] | null {
  const u = (t - track.t0) / track.step_s, i = Math.floor(u), n = track.xyz.length;
  if (i < 1 || i > n - 3) return null;
  const f = u - i, [a, b, c, d] = [track.xyz[i - 1], track.xyz[i], track.xyz[i + 1], track.xyz[i + 2]];
  return [0, 1, 2].map((k) => 0.5 * (2 * b[k] + (c[k] - a[k]) * f + (2 * a[k] - 5 * b[k] + 4 * c[k] - d[k]) * f * f + (3 * b[k] - a[k] - 3 * c[k] + d[k]) * f * f * f));
}

const TRAIL = 600;

export default forwardRef<GlobeHandle, Props>(function AtlasGlobe({ missions, selected, onSelect, pin, craft, clock, onFar }, ref) {
  const host = useRef<HTMLDivElement>(null);
  const layer = useRef<HTMLDivElement>(null);
  const stage = useRef<Stage>();
  const flight = useRef<{ from: THREE.Vector3; to: THREE.Vector3; d0: number; d1: number; k: number } | null>(null);
  const moving = useRef<{ craft: Craft; dot: THREE.Mesh; line: THREE.Line }[]>([]);
  const els = useRef(new Map<string, HTMLElement>());
  const live = useRef({ missions, selected, pin, onFar });
  live.current = { missions, selected, pin, onFar };
  const clusters = useRef(new Map<string, Mission[]>());
  const farCount = useRef(-1);
  const [loading, setLoading] = useState(true);
  const [failed, setFailed] = useState(false);

  const flyRef = useRef<GlobeHandle["flyTo"]>();
  useImperativeHandle(ref, () => {
    const fly = (dir: THREE.Vector3, dist: number) => {
      const s = stage.current;
      if (!s) return;
      const from = s.camera.position.clone();
      flight.current = { from: from.clone().normalize(), to: dir.normalize(), d0: from.length(), d1: dist, k: window.matchMedia("(prefers-reduced-motion: reduce)").matches ? 0.999 : 0 };
    };
    flyRef.current = (lat, lon, dist = 1.32) => fly(llToScene(lat, lon), dist);
    return {
      flyTo: (lat, lon, dist = 1.32) => fly(llToScene(lat, lon), dist),
      zoom: (factor) => {
        const p = stage.current?.camera.position;
        if (p) fly(p.clone(), Math.min(40, Math.max(1.07, 1 + (p.length() - 1) * factor)));
      },
      home: (dist = HOME) => fly(llToScene(8, 0), dist),
    };
  }, []);

  useEffect(() => {
    let s: Stage;
    try { s = new Stage(host.current!, 38); } catch { setFailed(true); return; }
    stage.current = s;
    s.stars();
    s.camera.near = 0.005;
    s.camera.updateProjectionMatrix();
    s.camera.position.copy(llToScene(8, 0, HOME));
    s.controls.enablePan = false;
    s.controls.minDistance = 1.07;
    s.controls.maxDistance = 40;
    const mat = new THREE.MeshBasicMaterial({ color: 0xffffff });
    const moon = new THREE.Mesh(new THREE.SphereGeometry(1, 180, 120), mat);
    s.scene.add(moon);
    const loader = new THREE.TextureLoader();
    const apply = (t: THREE.Texture) => {
      t.colorSpace = THREE.SRGBColorSpace;
      t.anisotropy = s.renderer.capabilities.getMaxAnisotropy();
      mat.map?.dispose();
      mat.map = t;
      mat.needsUpdate = true;
    };
    let sharp = false;
    loader.load("/textures/moon.jpg", (t) => { if (!sharp) apply(t); });
    if (s.renderer.capabilities.maxTextureSize >= 8192)
      loader.load("/textures/moon_atlas_8k.jpg", (t) => { sharp = true; apply(t); setLoading(false); }, undefined, () => setLoading(false));
    else setLoading(false);
    for (let lat = -60; lat <= 60; lat += 30) s.scene.add(new THREE.Line(new THREE.BufferGeometry().setFromPoints(Array.from({ length: 181 }, (_, i) => llToScene(lat, -180 + i * 2, 1.0008))), new THREE.LineBasicMaterial({ color: 0xbcd4ee, transparent: true, opacity: 0.1 })));
    for (let lon = -180; lon < 180; lon += 30) s.scene.add(new THREE.Line(new THREE.BufferGeometry().setFromPoints(Array.from({ length: 91 }, (_, i) => llToScene(-90 + i * 2, lon, 1.0008))), new THREE.LineBasicMaterial({ color: 0xbcd4ee, transparent: true, opacity: 0.1 })));

    const tiles = tileLayer(s.scene);
    const place = (el: HTMLElement | undefined, p: THREE.Vector3, show: boolean) => {
      if (!el) return false;
      if (!show) { el.style.display = "none"; return false; }
      const q = p.clone().project(s.camera);
      el.style.display = "";
      el.style.transform = `translate(${((q.x + 1) / 2) * s.el.clientWidth}px, ${((1 - q.y) / 2) * s.el.clientHeight}px)`;
      return true;
    };
    /** Hidden when the Moon is between the camera and the point. */
    const visible = (p: THREE.Vector3) => {
      const c = s.camera.position, d = p.clone().sub(c), len = d.length();
      d.divideScalar(len);
      const t = -c.dot(d);
      return t <= 0 || t >= len - 0.01 || c.lengthSq() - t * t > 0.998;
    };
    s.frame = (dt) => {
      const f = flight.current;
      if (f) {
        f.k = Math.min(1, f.k + dt / 1.4);
        const e = f.k * f.k * (3 - 2 * f.k);
        const turn = new THREE.Quaternion().slerp(new THREE.Quaternion().setFromUnitVectors(f.from, f.to), e);
        // Long trips lift off a little before coming down.
        const hop = Math.sin(Math.PI * e) * Math.max(0, f.from.angleTo(f.to) - 0.3) * 0.6;
        const d = 1 + Math.exp(Math.log(f.d0 - 1) * (1 - e) + Math.log(f.d1 - 1) * e) + hop;
        s.camera.position.copy(f.from).applyQuaternion(turn).multiplyScalar(d);
        if (f.k >= 1) flight.current = null;
      }
      const dist = s.camera.position.length();
      s.controls.rotateSpeed = Math.min(0.9, Math.max(0.03, (dist - 1) * 0.35));
      s.controls.zoomSpeed = Math.min(1, Math.max(0.12, (dist - 1) / dist * 1.4));
      tiles(s.camera.position);
      const { missions, selected, pin, onFar } = live.current;
      const taken: [number, number][] = [];
      // The pin label keeps its space, so mission names do not print over it.
      if (pin) { const q = llToScene(pin.lat, pin.lon, 1.003).project(s.camera); taken.push([((q.x + 1) / 2) * s.el.clientWidth, ((1 - q.y) / 2) * s.el.clientHeight]); }
      const near = dist < 1.9;
      const heads: { id: string; x: number; y: number }[] = [];
      let far: Mission | undefined, hidden = 0;
      clusters.current.clear();
      const rank = (m: Mission) => (m.id === selected ? 0 : m.type === "crewed landing" ? 1 : m.type === "rover" ? 2 : m.type === "landing" ? 3 : 4);
      for (const m of [...missions].sort((a, b) => rank(a) - rank(b))) {
        const el = els.current.get(m.id), p = llToScene(m.lat!, m.lon!, 1.003);
        if (!place(el, p, p.dot(s.camera.position.clone().sub(p)) > 0)) { hidden++; far ??= m; continue; }
        const q = p.project(s.camera), x = ((q.x + 1) / 2) * s.el.clientWidth, y = ((1 - q.y) / 2) * s.el.clientHeight;
        // Markers closer than a fingertip merge into the more important one, which shows a count.
        const head = m.id !== selected && heads.find((h) => Math.hypot(h.x - x, h.y - y) < (dist < 1.2 ? 9 : 17));
        if (head) { clusters.current.get(head.id)!.push(m); el!.style.display = "none"; continue; }
        heads.push({ id: m.id, x, y });
        clusters.current.set(m.id, [m]);
        const famous = m.id === "apollo-11" || m.id.startsWith("chandrayaan-3") || m.id.startsWith("chang-e-4");
        const label = m.id === selected || ((near || (famous && dist < 6)) && !taken.some(([a, b]) => Math.abs(a - x) < 130 && Math.abs(b - y) < 20));
        el!.classList.toggle("labelled", label);
        if (label) taken.push([x, y]);
      }
      for (const [id, group] of clusters.current) {
        const el = els.current.get(id)!;
        if (group.length > 1) el.dataset.n = String(group.length); else delete el.dataset.n;
        const names = group.map((m) => m.name).join(", ");
        if (el.title !== names) el.title = names;
      }
      if (hidden !== farCount.current) { farCount.current = hidden; onFar?.(hidden, far); }
      const pinEl = els.current.get("__pin");
      if (pin) { const p = llToScene(pin.lat, pin.lon, 1.003); place(pinEl, p, p.dot(s.camera.position.clone().sub(p)) > 0); }
      for (const { craft, dot, line } of moving.current) {
        const now = clock.current, p = at(craft.track!, now), el = els.current.get("c:" + craft.id);
        const still = craft.method === "approximate";
        line.visible = !!p || still;
        dot.visible = !!p && !still;
        if (still) { // a fixed, dashed ellipse: its position along the orbit is unknown
          const first = toScene(craft.track!.xyz[0], RM);
          if (el) place(el, first, visible(first));
          continue;
        }
        if (!p) { if (el) el.style.display = "none"; continue; }
        dot.position.copy(toScene(p, RM));
        dot.scale.setScalar(Math.min(1.4, dist / 4));
        const period = craft.track!.period_s ?? (craft.id === "p1" || craft.id === "p2" ? 93000 : 7100);
        const pos = line.geometry.getAttribute("position") as THREE.BufferAttribute;
        let last = dot.position;
        for (let i = 0; i < TRAIL; i++) {
          const q = at(craft.track!, now - (period * i) / TRAIL);
          if (q) last = toScene(q, RM);
          pos.setXYZ(i, last.x, last.y, last.z);
        }
        pos.needsUpdate = true;
        place(el, dot.position, visible(dot.position));
      }
    };
    const stop = () => { flight.current = null; };
    s.renderer.domElement.addEventListener("pointerdown", stop);
    s.renderer.domElement.addEventListener("wheel", stop);
    return () => { s.dispose(); stage.current = undefined; };
  }, []); // eslint-disable-line

  useEffect(() => {
    const s = stage.current;
    if (!s) return;
    const g = s.clear("craft");
    moving.current = (craft ?? []).filter((c) => c.track).map((c) => {
      const dot = s.dot(g, new THREE.Vector3(), c.color, 0.022);
      const geo = new THREE.BufferGeometry();
      geo.setAttribute("position", new THREE.BufferAttribute(new Float32Array(TRAIL * 3), 3));
      let line: THREE.Line;
      if (c.method === "approximate") {
        line = new THREE.Line(new THREE.BufferGeometry().setFromPoints(c.track!.xyz.map((p) => toScene(p, RM))), new THREE.LineDashedMaterial({ color: c.color, transparent: true, opacity: 0.55, dashSize: 0.18, gapSize: 0.14 }));
        line.computeLineDistances();
      } else line = new THREE.Line(geo, new THREE.LineBasicMaterial({ color: c.color, transparent: true, opacity: 0.8 }));
      line.frustumCulled = false;
      g.add(line);
      return { craft: c, dot, line };
    });
  }, [craft]);

  const keep = (id: string) => (el: HTMLElement | null) => { if (el) els.current.set(id, el); else els.current.delete(id); };
  if (failed) return <div className="at-nogl note warn">The 3D view needs WebGL, which this browser has not provided. The mission list still works.</div>;
  return <>
    <div className="at-canvas stage" ref={host} />
    <div className="at-marks" ref={layer}>
      {missions.map((m) => (
        <button key={m.id} ref={keep(m.id)} style={{ display: "none", "--c": colorOf(m.country) } as React.CSSProperties}
          className={`at-mark t-${m.type.replace(" ", "-")} o-${m.outcome} ${m.id === selected ? "sel" : ""}`}
          onClick={() => {
            // A cluster zooms in until its members separate.
            const dist = stage.current?.camera.position.length() ?? HOME;
            if ((clusters.current.get(m.id)?.length ?? 1) > 1 && dist > 1.16) flyRef.current?.(m.lat!, m.lon!, Math.max(1.12, 1 + (dist - 1) * 0.35));
            else onSelect(m.id);
          }} aria-label={`${m.name}, ${m.type}, ${m.outcome}`} title={m.name}>
          <i /><span>{m.name}</span>
        </button>
      ))}
      {pin && <div className="at-pin" ref={keep("__pin")}><i /><span>{pin.label}</span></div>}
      {(craft ?? []).filter((c) => c.track).map((c) => (
        <div key={c.id} ref={keep("c:" + c.id)} className="at-craft" style={{ color: c.color, display: "none" }}>
          {c.name}{c.method === "approximate" && " (approx.)"}
        </div>
      ))}
    </div>
    {loading && <div className="at-loading">sharpening surface map…</div>}
  </>;
});
