import { useEffect, useRef } from "react";
import * as THREE from "three";
import { Stage, body, toScene, llToScene } from "./scene";

const RE = 6378.137;
export type Positions = { t_utc: string; ids: string[]; r_ecef_km: number[]; v_ecef_kms: number[]; speed_inertial_kms: number[]; alt_km: number[] };

type Props = {
  positions?: Positions;
  colorOf: (id: string) => string | null;   // null = hidden
  colorKey: string;
  live: boolean;                            // dead-reckon between server updates
  selected?: string | null;
  track?: { r_ecef_km: number[][] } | null;
  station?: { lat: number; lon: number } | null;
  onPick: (id: string) => void;
  frameAlt?: number;                        // km: zoom so this altitude fits (0 = default view)
};

export default function EarthGlobe({ positions, colorOf, colorKey, live, selected, track, station, onPick, frameAlt = 0 }: Props) {
  const host = useRef<HTMLDivElement>(null);
  const stage = useRef<Stage>();
  const state = useRef<{ base?: Float32Array; vel?: Float32Array; ids: string[]; at: number; points?: THREE.Points; live: boolean; sel: number; marker?: THREE.Object3D; arrow?: THREE.ArrowHelper }>({ ids: [], at: 0, live: true, sel: -1 });
  const pick = useRef(onPick);
  pick.current = onPick;
  state.current.live = live;

  useEffect(() => {
    const s = new Stage(host.current!);
    stage.current = s;
    s.stars();
    body(s, "/textures/earth.jpg", false);
    s.view(llToScene(18, 75, 4.2));
    s.controls.minDistance = 1.25;
    s.controls.maxDistance = 30;
    const marker = new THREE.Mesh(new THREE.RingGeometry(0.022, 0.032, 24), new THREE.MeshBasicMaterial({ color: 0xffffff, side: THREE.DoubleSide, depthTest: false }));
    marker.visible = false;
    s.scene.add(marker);
    const arrow = new THREE.ArrowHelper(new THREE.Vector3(1, 0, 0), new THREE.Vector3(), 0.3, 0xE69F00, 0.07, 0.035);
    arrow.visible = false;
    s.scene.add(arrow);
    state.current.marker = marker;
    state.current.arrow = arrow;

    let since = 0;
    s.frame = (dt) => {
      const st = state.current;
      since += dt;
      if (!st.points || !st.base || !st.vel) return;
      const attr = st.points.geometry.getAttribute("position") as THREE.BufferAttribute;
      if (since > 0.1) {
        since = 0;
        const el = st.live ? (performance.now() - st.at) / 1000 : 0;
        const a = attr.array as Float32Array;
        for (let i = 0; i < a.length; i++) a[i] = st.base[i] + st.vel[i] * el;
        attr.needsUpdate = true;
      }
      const sel = st.sel;
      marker.visible = arrow.visible = sel >= 0;
      if (sel >= 0) {
        marker.position.fromBufferAttribute(attr, sel);
        marker.quaternion.copy(s.camera.quaternion);
        const v = new THREE.Vector3(st.vel[3 * sel], st.vel[3 * sel + 1], st.vel[3 * sel + 2]).normalize();
        arrow.position.copy(marker.position);
        arrow.setDirection(v);
      }
    };

    let down = [0, 0];
    const dom = s.renderer.domElement;
    const onDown = (e: PointerEvent) => (down = [e.clientX, e.clientY]);
    const onUp = (e: PointerEvent) => {
      const st = state.current;
      if (Math.hypot(e.clientX - down[0], e.clientY - down[1]) > 4 || !st.points) return;
      const rect = dom.getBoundingClientRect();
      const mx = e.clientX - rect.left, my = e.clientY - rect.top;
      const attr = st.points.geometry.getAttribute("position") as THREE.BufferAttribute;
      const col = st.points.geometry.getAttribute("color") as THREE.BufferAttribute;
      const p = new THREE.Vector3(), cam = s.camera.position;
      let best = -1, bd = 10;
      for (let i = 0; i < attr.count; i++) {
        if (col.getW(i) === 0) continue;
        p.fromBufferAttribute(attr, i);
        const dir = p.clone().sub(cam), len = dir.length();
        dir.divideScalar(len);
        const tc = -cam.dot(dir);                       // occlusion by the Earth
        if (tc > 0 && tc < len && cam.lengthSq() - tc * tc < 1) continue;
        p.project(s.camera);
        if (p.z > 1) continue;
        const d = Math.hypot(((p.x + 1) / 2) * rect.width - mx, ((1 - p.y) / 2) * rect.height - my);
        if (d < bd) { bd = d; best = i; }
      }
      if (best >= 0) pick.current(st.ids[best]);
    };
    dom.addEventListener("pointerdown", onDown);
    dom.addEventListener("pointerup", onUp);
    return () => { s.dispose(); state.current.points = undefined; };
  }, []);

  useEffect(() => {
    const s = stage.current;
    if (!s || !positions) return;
    const n = positions.ids.length;
    const base = new Float32Array(n * 3), vel = new Float32Array(n * 3), col = new Float32Array(n * 4);
    const c = new THREE.Color(), memo = new Map<string, number[]>();
    for (let i = 0; i < n; i++) {
      const r = positions.r_ecef_km, v = positions.v_ecef_kms, j = 3 * i;
      base[j] = r[j] / RE; base[j + 1] = r[j + 2] / RE; base[j + 2] = -r[j + 1] / RE;
      vel[j] = v[j] / RE; vel[j + 1] = v[j + 2] / RE; vel[j + 2] = -v[j + 1] / RE;
      const hex = colorOf(positions.ids[i]);
      if (!hex) { base[j] = base[j + 1] = base[j + 2] = vel[j] = vel[j + 1] = vel[j + 2] = 0; continue; }
      let rgb = memo.get(hex);
      if (!rgb) { c.set(hex); rgb = [c.r, c.g, c.b, 1]; memo.set(hex, rgb); }
      col.set(rgb, 4 * i);
    }
    const g = s.clear("sats");
    const geo = new THREE.BufferGeometry();
    geo.setAttribute("position", new THREE.BufferAttribute(base.slice(), 3));
    geo.setAttribute("color", new THREE.BufferAttribute(col, 4));
    geo.boundingSphere = new THREE.Sphere(new THREE.Vector3(), 100);
    const pts = new THREE.Points(geo, new THREE.PointsMaterial({ size: 2.2, sizeAttenuation: false, vertexColors: true, transparent: true, alphaTest: 0.1 }));
    g.add(pts);
    Object.assign(state.current, { base, vel, ids: positions.ids, at: performance.now(), points: pts });
  }, [positions, colorKey]); // eslint-disable-line

  useEffect(() => {
    state.current.sel = selected ? state.current.ids.indexOf(selected) : -1;
  }, [selected, positions]);

  useEffect(() => {
    const s = stage.current!;
    const g = s.clear("track");
    if (track) {
      s.line(g, track.r_ecef_km.map((p) => toScene(p, RE)), "#E69F00", 2);
      s.line(g, track.r_ecef_km.map((p) => toScene(p, RE).normalize().multiplyScalar(1.004)), "#ffffff", 1.5, 0.55);
    }
  }, [track]);

  useEffect(() => {
    const s = stage.current!;
    const g = s.clear("station");
    if (station) s.dot(g, llToScene(station.lat, station.lon, 1.006), "#ff5d73", 0.012);
  }, [station?.lat, station?.lon]); // eslint-disable-line

  const framed = useRef(0);
  useEffect(() => {
    const s = stage.current!;
    if (frameAlt === framed.current) return;
    framed.current = frameAlt;
    s.camera.position.setLength(frameAlt ? Math.min(30, Math.max(3, (1 + frameAlt / RE) * 3.1)) : 4.2);
  }, [frameAlt]);

  return <div className="stage" ref={host} />;
}
