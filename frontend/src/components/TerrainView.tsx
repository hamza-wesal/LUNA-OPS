import { useEffect, useRef } from "react";
import * as THREE from "three";
import { Stage } from "./scene";

export type Grid = { width: number; height: number; cell_m: number; elevation_m: number[]; slope_deg: number[]; roughness_m: number[]; hazard: number[]; illumination: number[]; comm: number[] };
export type Overlay = "elevation" | "slope" | "roughness" | "hazard" | "illumination" | "comm";
export type Route = { key: string; color: string; uv: number[][] };

const SPAN = 10;
const OBLIQUE = new THREE.Vector3(1.2, 7.8, 9.2), TARGET = new THREE.Vector3(0, 0.3, 0.5);
const TOP = new THREE.Vector3(0, 18, 0.01), MIDDLE = new THREE.Vector3();
function ramp(stops: string[], t: number, out: THREE.Color) {
  const x = Math.min(1, Math.max(0, t)) * (stops.length - 1), i = Math.min(stops.length - 2, Math.floor(x));
  return out.set(stops[i]).lerp(new THREE.Color(stops[i + 1]), x - i);
}
export const RAMPS: Record<Overlay, string[]> = {
  elevation: ["#2b2f38", "#6b6f78", "#a9abb0", "#e8e6e1"],
  slope: ["#1d4f5c", "#3f8f6b", "#d9b84a", "#c8503c"],
  roughness: ["#20233a", "#4b4f8f", "#b06aa8", "#f4c9a8"],
  hazard: ["#6d7178", "#e0453a"],
  illumination: ["#10131f", "#35406a", "#c58b3a", "#ffe9a8"],
  comm: ["#b23a48", "#d99b3f", "#8fbf6f", "#3fb8c4"],
};
export const range = (a: number[]) => { let lo = Infinity, hi = -Infinity; for (const v of a) { if (v == null) continue; if (v < lo) lo = v; if (v > hi) hi = v; } return [lo, hi]; };

type Props = {
  grid: Grid; overlay: Overlay; routes?: Route[]; exaggeration?: number;
  rover?: { uv: number[][]; fraction: number; blackout?: boolean } | null;
  start?: number[]; goal?: number[];
  onPickUv?: (u: number, v: number) => void;
};

export default function TerrainView({ grid, overlay, routes = [], exaggeration = 1.6, rover, start, goal, onPickUv }: Props) {
  const host = useRef<HTMLDivElement>(null);
  const stage = useRef<Stage>();
  const mesh = useRef<THREE.Mesh>();
  const pick = useRef(onPickUv);
  pick.current = onPickUv;

  const [lo] = range(grid.elevation_m);
  const unit = SPAN / (grid.cell_m * (grid.width - 1));       // scene units per metre
  const depth = SPAN * (grid.height - 1) / (grid.width - 1);
  const point = (u: number, v: number, lift = 0.03) => {
    const c = Math.min(grid.width - 1, Math.max(0, Math.round(u * (grid.width - 1))));
    const r = Math.min(grid.height - 1, Math.max(0, Math.round(v * (grid.height - 1))));
    return new THREE.Vector3((u - 0.5) * SPAN, ((grid.elevation_m[r * grid.width + c] ?? lo) - lo) * unit * exaggeration + lift, (v - 0.5) * depth);
  };

  useEffect(() => {
    const s = new Stage(host.current!, 38);
    stage.current = s;
    s.view(OBLIQUE, TARGET);
    s.controls.maxDistance = 40;
    s.scene.add(new THREE.HemisphereLight(0xdfe8ff, 0x30333b, 1.1));
    const sun = new THREE.DirectionalLight(0xffffff, 2.2);
    sun.position.set(-8, 4, 3);
    s.scene.add(sun);
    let down = [0, 0];
    const dom = s.renderer.domElement, ray = new THREE.Raycaster();
    dom.addEventListener("pointerdown", (e) => (down = [e.clientX, e.clientY]));
    dom.addEventListener("pointerup", (e) => {
      if (!pick.current || !mesh.current || Math.hypot(e.clientX - down[0], e.clientY - down[1]) > 4) return;
      const rect = dom.getBoundingClientRect();
      ray.setFromCamera(new THREE.Vector2(((e.clientX - rect.left) / rect.width) * 2 - 1, -((e.clientY - rect.top) / rect.height) * 2 + 1), s.camera);
      const hit = ray.intersectObject(mesh.current)[0];
      if (hit?.uv) pick.current(hit.uv.x, 1 - hit.uv.y);
    });
    return () => { s.dispose(); mesh.current = undefined; };
  }, []);

  useEffect(() => {
    const s = stage.current!, g = s.clear("terrain");
    const geo = new THREE.PlaneGeometry(SPAN, depth, grid.width - 1, grid.height - 1);
    geo.rotateX(-Math.PI / 2);
    const pos = geo.getAttribute("position") as THREE.BufferAttribute;
    const colors = new Float32Array(pos.count * 3), c = new THREE.Color();
    const values = overlay === "elevation" ? grid.elevation_m : overlay === "slope" ? grid.slope_deg : overlay === "roughness" ? grid.roughness_m
      : overlay === "hazard" ? grid.hazard : overlay === "illumination" ? grid.illumination : grid.comm;
    let [vlo, vhi] = range(values);
    if (overlay === "slope") { vlo = 0; vhi = 30; }
    if (overlay === "hazard" || overlay === "illumination" || overlay === "comm") { vlo = 0; vhi = 1; }
    if (overlay === "roughness") { const sorted = values.filter((v) => v != null).sort((a, b) => a - b); vhi = sorted[Math.floor(sorted.length * 0.98)]; }
    for (let i = 0; i < pos.count; i++) {
      pos.setY(i, ((grid.elevation_m[i] ?? lo) - lo) * unit * exaggeration);
      ramp(RAMPS[overlay], ((values[i] ?? vlo) - vlo) / (vhi - vlo || 1), c);
      colors.set([c.r, c.g, c.b], i * 3);
    }
    geo.setAttribute("color", new THREE.BufferAttribute(colors, 3));
    geo.computeVertexNormals();
    const m = new THREE.Mesh(geo, new THREE.MeshLambertMaterial({ vertexColors: true }));
    mesh.current = m;
    g.add(m);
  }, [grid, overlay, exaggeration]); // eslint-disable-line

  useEffect(() => {
    const s = stage.current!, g = s.clear("routes");
    routes.forEach((r, i) => {
      const pts: THREE.Vector3[] = [];
      for (let k = 0; k < r.uv.length; k++) {
        const a = r.uv[k], b = r.uv[Math.min(k + 1, r.uv.length - 1)];
        for (let t = 0; t < 1; t += 0.34) pts.push(point(a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, 0.035 + i * 0.006));
      }
      s.line(g, pts, r.color, 3);
    });
    const pin = (uv: number[] | undefined, color: string) => {
      if (!uv) return;
      const p = point(uv[0], uv[1], 0);
      s.line(g, [p, p.clone().setY(p.y + 0.7)], color, 2);
      s.dot(g, p.clone().setY(p.y + 0.7), color, 0.09);
    };
    pin(start, "#5fe0a0");
    pin(goal, "#ff5d73");
  }, [grid, routes, start?.[0], start?.[1], goal?.[0], goal?.[1], exaggeration]); // eslint-disable-line

  const car = useRef<{ body: THREE.Group; ring: THREE.Mesh }>();
  useEffect(() => {
    const g = stage.current!.clear("rover");
    const body = new THREE.Group();
    body.add(new THREE.Mesh(new THREE.BoxGeometry(0.22, 0.07, 0.15), new THREE.MeshLambertMaterial({ color: 0xf2c14e })));
    for (const [dx, dz] of [[-0.09, -0.1], [0.09, -0.1], [-0.09, 0.1], [0.09, 0.1], [0, -0.1], [0, 0.1]]) {
      const w = new THREE.Mesh(new THREE.CylinderGeometry(0.04, 0.04, 0.03, 12), new THREE.MeshLambertMaterial({ color: 0x20242c }));
      w.rotation.x = Math.PI / 2;
      w.position.set(dx, -0.045, dz);
      body.add(w);
    }
    const ring = new THREE.Mesh(new THREE.TorusGeometry(0.22, 0.016, 8, 40), new THREE.MeshBasicMaterial({ color: 0x4fe0c0 }));
    ring.rotation.x = Math.PI / 2;
    g.add(body, ring);
    car.current = { body, ring };
  }, []);

  useEffect(() => {
    const c = car.current!;
    c.body.visible = c.ring.visible = !!rover && rover.uv.length >= 2;
    if (!rover || rover.uv.length < 2) return;
    const x = rover.fraction * (rover.uv.length - 1), k = Math.min(rover.uv.length - 2, Math.floor(x)), t = x - k;
    const a = rover.uv[k], b = rover.uv[k + 1];
    const p = point(a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, 0.09);
    c.body.position.copy(p);
    c.body.rotation.y = -Math.atan2((b[1] - a[1]) * depth, (b[0] - a[0]) * SPAN);
    c.ring.position.copy(p);
    (c.ring.material as THREE.MeshBasicMaterial).color.set(rover.blackout ? 0xff4d5e : 0x4fe0c0);
  }, [grid, rover?.uv, rover?.fraction, rover?.blackout, exaggeration]); // eslint-disable-line

  return <>
    <div className="stage" ref={host} />
    <div className="views">
      <button onClick={() => stage.current?.view(OBLIQUE, TARGET)}>3D view</button>
      <button onClick={() => stage.current?.view(TOP, MIDDLE)}>Top-down map</button>
      <span className="chip">{((grid.cell_m * (grid.width - 1)) / 1000).toFixed(0)} × {((grid.cell_m * (grid.height - 1)) / 1000).toFixed(0)} km · heights ×{exaggeration}</span>
    </div>
  </>;
}
