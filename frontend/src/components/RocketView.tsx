import { useEffect, useMemo, useRef, useState } from "react";
import * as THREE from "three";
import { Stage } from "./scene";
import { autoplay } from "./ui";
import { fmt } from "../api";
import { REAL_ROCKETS } from "../data/rockets";
import "./rocket.css";

export const DENSITY = 1030; // kg/m3, bulk LOX/kerosene
const G0 = 9.80665;
const COLORS = [0xe8edf3, 0xc9d4e2, 0xe8edf3, 0xc9d4e2, 0xe8edf3];

export function liveStats(v: any) {
  const st = v.stages;
  const stages = st.map((s: any, i: number) => {
    const m0 = v.payload_kg + st.slice(i).reduce((a: number, x: any) => a + x.dry_kg + x.prop_kg, 0) + (i === 0 ? v.fairing_kg : 0);
    return { m0, dv: s.isp_s * G0 * Math.log(m0 / (m0 - s.prop_kg)), twr: (s.thrust_kN * 1000) / (m0 * G0) };
  });
  return { liftoff: stages[0].m0, twr: stages[0].twr, dv: stages.reduce((a: number, s: any) => a + s.dv, 0), stages };
}

/** Illustrative geometry in metres. Only tank length follows from physics (mass / density / area). */
export function geometry(v: any) {
  const d = Math.min(30, Math.max(0.1, v.diameter_m || 3.7));
  const area = (Math.PI * d * d) / 4;
  let y = 0;
  const stages = v.stages.map((s: any, i: number) => {
    const tank = Math.max(0, s.prop_kg || 0) / (s.density_kgm3 || DENSITY) / area;
    const n = s.engines || (i === 0 && v.stages.length > 1 ? 9 : 1);
    // Total nozzle exit area grows with thrust (~70 kN per m2 at lift-off, wider for upper stages).
    const nozR = Math.min(Math.sqrt(Math.max(0, s.thrust_kN) / n / (i ? 90 : 900) / Math.PI), (d / 2) * (n === 1 ? 0.75 : n < 6 ? 0.32 : 0.23));
    const nozL = nozR * 1.7;
    const skirt = d * 0.35;
    const base = y;
    y += tank + skirt + (i < v.stages.length - 1 ? d * 0.6 : 0);
    return { base, tank, skirt, top: y, n, nozR, nozL };
  });
  const payloadSide = Math.cbrt(Math.max(0, v.payload_kg) / 150); // 150 kg/m3 packed spacecraft
  const fd = d * 1.15;
  const fairing = Math.max(d * 2.2, payloadSide * 1.6);
  const lift = stages[0].nozL;
  return { d, fd, stages, fairing, payload: Math.min(payloadSide, fd * 0.7), top: y, lift, height: y + fairing + lift };
}

const mat = (color: number, extra: any = {}) => new THREE.MeshStandardMaterial({ color, roughness: 0.55, metalness: 0.25, ...extra });
const cyl = (g: THREE.Object3D, rt: number, rb: number, h: number, y: number, m: THREE.Material, x = 0, z = 0) => {
  const mesh = new THREE.Mesh(new THREE.CylinderGeometry(rt, rb, h, 40), m);
  mesh.position.set(x, y + h / 2, z); g.add(mesh); return mesh;
};
function label(g: THREE.Object3D, text: string, x: number, y: number, size: number, align = 0, color = "#cfe3f5") {
  const c = document.createElement("canvas"), ctx = c.getContext("2d")!;
  const font = "600 40px system-ui, sans-serif";
  ctx.font = font;
  c.width = Math.ceil(ctx.measureText(text).width) + 16; c.height = 54;
  ctx.font = font; ctx.fillStyle = color; ctx.textBaseline = "middle"; ctx.fillText(text, 8, 28);
  const map = new THREE.CanvasTexture(c); map.colorSpace = THREE.SRGBColorSpace;
  const s = new THREE.Sprite(new THREE.SpriteMaterial({ map, depthTest: false, transparent: true }));
  s.scale.set((size * c.width) / c.height, size, 1);
  s.center.set(align, 0.5); s.position.set(x, y, 0); s.renderOrder = 5; g.add(s);
}

function build(v: any, geo: ReturnType<typeof geometry>) {
  const root = new THREE.Group();
  const r = geo.d / 2;
  const dark = () => mat(0x28303c, { metalness: 0.6 });
  const stages = geo.stages.map((s: any, i: number) => {
    const g = new THREE.Group();
    const base = s.base + geo.lift;
    cyl(g, r, r, s.skirt, base, dark());
    cyl(g, r, r, s.tank, base + s.skirt, mat(COLORS[i]));
    cyl(g, r * 1.008, r * 1.008, geo.d * 0.07, base + s.skirt + s.tank * 0.55, mat(0x4cc2d6));
    if (i < geo.stages.length - 1) cyl(g, r, r, geo.d * 0.6, base + s.skirt + s.tank, dark());
    // engines: one in the centre when there are several, the rest on a ring
    const centre = s.n === 1 || s.n >= 6 ? 1 : 0, ring = s.n - centre;
    const flames: THREE.Mesh[] = [];
    for (let k = 0; k < Math.min(s.n, 40); k++) {
      const a = ((k - centre) / Math.max(1, ring)) * Math.PI * 2;
      const off = k < centre ? 0 : r - s.nozR * 1.05;
      const x = Math.cos(a) * off, z = Math.sin(a) * off;
      cyl(g, s.nozR * 0.4, s.nozR, s.nozL, base - s.nozL, dark(), x, z);
      const f = new THREE.Mesh(new THREE.ConeGeometry(s.nozR * 0.9, s.nozL * 4, 20, 1, true),
        new THREE.MeshBasicMaterial({ color: 0xffa545, transparent: true, opacity: 0.75, depthWrite: false }));
      f.rotation.x = Math.PI; f.position.set(x, base - s.nozL * 3, z); f.visible = false; g.add(f); flames.push(f);
    }
    root.add(g);
    return { g, flames, base };
  });
  const top = geo.top + geo.lift;
  const payload = new THREE.Group();
  if (geo.payload > 0) { const p = new THREE.Mesh(new THREE.BoxGeometry(geo.payload, geo.payload, geo.payload), mat(0xd8a93c, { metalness: 0.7 })); p.position.y = top + geo.payload / 2 + geo.fairing * 0.05; payload.add(p); }
  root.add(payload);
  const halves: THREE.Group[] = [];
  const fr = geo.fd / 2, barrel = geo.fairing * 0.5;
  const profile = [new THREE.Vector2(r, 0), new THREE.Vector2(fr, geo.fairing * 0.08)];
  for (let k = 0; k <= 10; k++) profile.push(new THREE.Vector2(fr * Math.cos((k / 10) * (Math.PI / 2)), barrel + (geo.fairing - barrel) * Math.sin((k / 10) * (Math.PI / 2))));
  for (const side of [0, 1]) {
    const h = new THREE.Group();
    // see-through front half so the payload is visible
    const m = new THREE.Mesh(new THREE.LatheGeometry(profile, 24, side * Math.PI + Math.PI / 2, Math.PI),
      mat(0xf2f5f8, { side: THREE.DoubleSide, transparent: true, opacity: side ? 0.95 : 0.4 }));
    m.position.y = top; h.add(m); root.add(h); halves.push(h);
  }
  return { root, stages, halves, payload };
}

function person(g: THREE.Group, x: number) {
  const m = mat(0xffc857);
  cyl(g, 0.09, 0.09, 0.8, 0, m, x - 0.12); cyl(g, 0.09, 0.09, 0.8, 0, m, x + 0.12);
  cyl(g, 0.24, 0.18, 0.65, 0.8, m, x);
  const head = new THREE.Mesh(new THREE.SphereGeometry(0.13, 16, 12), m); head.position.set(x, 1.57, 0); g.add(head);
}

// Simplified outlines, to the published height and core diameter: enough to tell the rockets apart.
function silhouette(g: THREE.Group, x: number, name: string, h: number, d: number) {
  const body = new THREE.MeshBasicMaterial({ color: 0x4a5d78 }), dark = new THREE.MeshBasicMaterial({ color: 0x28354a });
  const r = d / 2;
  // [radius at bottom, radius at top, from, to] as fractions of core radius and height
  const parts: number[][] = name === "Saturn V"
    ? [[1, 1, 0, 0.38], [1, 1, 0.39, 0.61], [1, 0.65, 0.61, 0.65], [0.65, 0.65, 0.65, 0.76], [0.65, 0.39, 0.76, 0.84], [0.39, 0.39, 0.84, 0.88], [0.39, 0.04, 0.88, 0.91], [0.06, 0.06, 0.91, 1]]
    : name === "Falcon 9" ? [[1, 1, 0, 0.6], [1, 1, 0.61, 0.8], [1, 1.4, 0.8, 0.82], [1.4, 1.4, 0.82, 0.9], [1.4, 0, 0.9, 1]]
      : name === "LVM3" ? [[1, 1, 0, 0.55], [1, 1, 0.56, 0.74], [1.25, 1.25, 0.74, 0.88], [1.25, 0, 0.88, 1]]
        : [[1, 1, 0, 0.65], [1, 1, 0.66, 0.86], [1, 0, 0.86, 1]];
  for (const [r0, r1, a, b] of parts) cyl(g, r * r1, r * r0, h * (b - a), h * a, body, x);
  cyl(g, r * 0.7, r * 0.9, h * 0.015, -h * 0.001, dark, x);
  if (name === "LVM3") for (const side of [-1, 1]) {
    cyl(g, r * 0.8, r * 0.8, h * 0.55, 0, body, x + side * r * 1.9);
    cyl(g, 0, r * 0.8, h * 0.06, h * 0.55, body, x + side * r * 1.9);
  }
}

export default function RocketView({ vehicle, sim }: { vehicle: any; sim?: any }) {
  const el = useRef<HTMLDivElement>(null);
  const stage = useRef<Stage>();
  const model = useRef<ReturnType<typeof build>>();
  const [mode, setMode] = useState<"design" | "flight">("design");
  const [compare, setCompare] = useState(() => window.innerWidth > 700);
  const [t, setT] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [speed, setSpeed] = useState(15);
  const [failed, setFailed] = useState(false);
  const flight = mode === "flight" && !!sim;
  const shown = flight ? sim.vehicle : vehicle;
  const geo = useMemo(() => geometry(shown), [JSON.stringify(shown)]); // eslint-disable-line
  const end = sim ? sim.series.t_s.at(-1) : 0;

  useEffect(() => {
    try {
      const s = new Stage(el.current!, 32);
      s.camera.far = 5000;
      s.scene.add(new THREE.HemisphereLight(0xdfefff, 0x1a2230, 1.6));
      const sun = new THREE.DirectionalLight(0xffffff, 1.8); sun.position.set(4, 3, 5); s.scene.add(sun);
      stage.current = s;
      return () => { s.dispose(); stage.current = undefined; };
    } catch { setFailed(true); }
  }, []);

  useEffect(() => { setT(0); setPlaying(false); }, [sim]);

  useEffect(() => {
    const s = stage.current; if (!s) return;
    const g = s.clear("rocket");
    const m = build(shown, geo); model.current = m;
    g.add(m.root);
    const H = geo.height;
    const text = Math.max(H, compare && !flight ? 111 : 8) * (window.innerWidth > 700 ? 0.034 : 0.044);
    let left = -geo.fd / 2, right = geo.fd / 2, tall = H;
    if (!flight) {
      // dimension lines
      const x = -geo.fd / 2 - H * 0.05, tick = H * 0.015;
      const line = (a: number[], b: number[]) => s.line(g, [new THREE.Vector3(a[0], a[1], 0), new THREE.Vector3(b[0], b[1], 0)], "#6fa8c8", 1.4);
      line([x, 0], [x, H]); line([x - tick, 0], [x + tick, 0]); line([x - tick, H], [x + tick, H]);
      const real = REAL_ROCKETS.find((c) => shown.name?.startsWith(c.name));
      label(g, real ? `model ${fmt(H, 0)} m · real ${fmt(real.h, 0)} m` : `${fmt(H, 1)} m`, x - tick, H / 2, text * 1.2, 1);
      label(g, `⌀ ${fmt(geo.d, 1)} m`, 0, H + text * 1.2, text, 0.5);
      const rx = geo.fd / 2 + H * 0.03;
      geo.stages.forEach((st: any, i: number) => {
        const y = st.base + geo.lift + st.skirt + st.tank / 2;
        line([geo.d / 2, y], [rx, y]);
        label(g, `S${i + 1} tank ${fmt(st.tank, 1)} m`, rx, y, text, 0);
      });
      line([geo.fd / 2, geo.top + geo.lift + geo.fairing / 2], [rx, geo.top + geo.lift + geo.fairing / 2]);
      label(g, `fairing ${fmt(geo.fairing, 1)} m`, rx, geo.top + geo.lift + geo.fairing / 2, text, 0);
      left = x - text * (real ? 11 : 5); right = rx + text * 6.5;
      const px = left - Math.max(1, H * 0.02);
      person(g, px);
      label(g, "1.7 m", px, 1.7 + text, text * 0.85, 0.5, "#ffc857");
      left = px - text * 2;
      if (compare) {
        let cx = right;
        for (const c of REAL_ROCKETS) {
          const gap = Math.max(c.d / 2 + H * 0.06, text * 2.6);
          cx += gap; silhouette(g, cx, c.name, c.h, c.d);
          label(g, c.name, cx, c.h + text * 1.6, text * 0.85, 0.5, "#93a8c2");
          label(g, `${c.h} m`, cx, c.h + text * 0.6, text * 0.75, 0.5, "#6f839d");
          cx += gap; tall = Math.max(tall, c.h);
        }
        right = cx;
      }
      const ground = new THREE.Mesh(new THREE.PlaneGeometry(right - left + H * 0.2, Math.max(geo.d * 4, H * 0.15)), new THREE.MeshBasicMaterial({ color: 0x16202e }));
      ground.rotation.x = -Math.PI / 2; ground.position.set((left + right) / 2, -0.02, 0); g.add(ground);
    }
    const frame = () => {
      const w = el.current!.clientWidth, h = el.current!.clientHeight;
      const k = 2 * Math.tan((s.camera.fov * Math.PI) / 360);
      const needH = (flight ? H * 1.9 : tall + text * 4), needW = flight ? geo.fd * 3 : right - left;
      const dist = Math.max(needH / k, needW / (k * (w / h))) * 1.08 * s.camera.zoom;
      const target = new THREE.Vector3(flight ? 0 : (left + right) / 2, flight ? H / 2 : (tall + text * 2) / 2, 0);
      s.controls.minDistance = dist * 0.15; s.controls.maxDistance = dist * 3;
      s.camera.near = dist / 200; s.camera.far = dist * 10; s.camera.updateProjectionMatrix();
      s.view(new THREE.Vector3(target.x, target.y, dist), target);
    };
    frame();
    const ro = new ResizeObserver(() => { s.resize(); frame(); });
    ro.observe(el.current!);
    return () => ro.disconnect();
  }, [geo, flight, compare]); // eslint-disable-line

  useEffect(() => {
    if (!playing || !flight) return;
    let last = performance.now();
    const id = setInterval(() => {
      const now = performance.now(), dt = (now - last) / 1000; last = now;
      setT((x) => Math.min(end, x + dt * speed));
    }, 40);
    return () => clearInterval(id);
  }, [playing, flight, speed, end]);
  useEffect(() => { if (t >= end && end) setPlaying(false); }, [t, end]);

  // Pose the model from the simulated time series and events.
  let idx = 0;
  if (flight) while (idx < sim.series.t_s.length - 1 && sim.series.t_s[idx + 1] <= t) idx++;
  const events: any[] = flight ? sim.events : [];
  const at = (re: RegExp) => events.filter((e) => re.test(e.name)).map((e) => e.t_s);
  const seps = at(/ separation$/), fairingAt = at(/^Fairing jettison/)[0];
  const current = seps.filter((x) => t >= x).length;
  const coast = sim?.vehicle.stage_sep_coast_s ?? 5;
  const burning = flight && t < end && !(current > 0 && t < seps[current - 1] + coast) && !events.some((e) => /No liftoff/.test(e.name));
  useEffect(() => {
    const m = model.current; if (!m) return;
    const H = geo.height;
    m.stages.forEach((st, i) => {
      const since = flight && seps[i] !== undefined ? t - seps[i] : -1;
      st.g.visible = since < 40;
      st.g.position.set(since >= 0 ? since * H * 0.008 : 0, since >= 0 ? -since * H * 0.03 : 0, 0);
      st.g.rotation.z = since >= 0 ? -since * 0.03 : 0;
      st.flames.forEach((f) => { f.visible = burning && i === current; f.scale.y = 0.9 + 0.2 * Math.random(); });
    });
    const since = flight && fairingAt !== undefined ? t - fairingAt : -1;
    m.halves.forEach((h, k) => {
      const dir = k ? -1 : 1;
      h.visible = since < 30;
      h.position.set(since >= 0 ? dir * since * H * 0.02 : 0, since >= 0 ? -since * H * 0.015 : 0, 0);
    });
    // Tilt about the middle of the vehicle: 90 degrees flight-path angle is upright.
    const tilt = flight ? ((90 - sim.series.fpa_deg[idx]) * Math.PI) / 180 : 0;
    m.root.rotation.z = -tilt;
    const c = H / 2;
    m.root.position.set(-Math.sin(tilt) * c, c - Math.cos(tilt) * c, 0);
  });

  const s = sim?.series;
  return (
    <div className="rv">
      <div className="rv-bar">
        <button className={!flight ? "on" : ""} onClick={() => { setMode("design"); setPlaying(false); }}>Design</button>
        <button className={flight ? "on" : ""} disabled={!sim} onClick={() => { setMode("flight"); setT(0); setPlaying(autoplay()); }}>▶ Fly the ascent</button>
        {!flight && <label><input type="checkbox" checked={compare} onChange={(e) => setCompare(e.target.checked)} /> Compare real rockets</label>}
        <span className="tag sim">ILLUSTRATIVE GEOMETRY</span>
      </div>
      <div className="rv-stage">
        <div className="stage" ref={el} />
        {failed && <div className="note warn">3D view needs WebGL.</div>}
        {flight && <div className="rv-hud mono">
          <b>T+{fmt(t, 0)} s</b><span>{fmt(s.alt_km[idx], 1)} km</span><span>{fmt(s.vel_ms[idx], 0)} m/s</span><span>{fmt(s.accel_g[idx], 1)} g</span>
          <em>{[...events].reverse().find((e) => e.t_s <= t)?.name}</em>
        </div>}
      </div>
      {flight && <div className="timebar">
        <button onClick={() => { if (t >= end) setT(0); setPlaying(!playing); }}>{playing ? "Pause" : "Play"}</button>
        <input type="range" aria-label="Flight time" min={0} max={end} step={0.5} value={t} onChange={(e) => { setPlaying(false); setT(Number(e.target.value)); }} />
        <select aria-label="Playback speed" value={speed} onChange={(e) => setSpeed(Number(e.target.value))}>{[1, 5, 15, 40].map((x) => <option key={x} value={x}>{x}×</option>)}</select>
      </div>}
      <p className="muted rv-note">{flight ? "Attitude shows the flight-path angle from the last simulation; separation motion is cosmetic." :
        <>Tank length = propellant mass ÷ density ({DENSITY} kg/m³ unless a preset says otherwise) ÷ cross-section. Engines, fairing and interstages are drawn for scale only, so height differs from real vehicles.
          {compare && <> Silhouette heights: {REAL_ROCKETS.map((r, i) => <span key={r.name}>{i ? ", " : ""}<a href={r.url} target="_blank" rel="noopener noreferrer">{r.name}</a></span>)}.</>}</>}</p>
    </div>
  );
}
