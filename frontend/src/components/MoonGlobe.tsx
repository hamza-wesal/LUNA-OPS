import { useEffect, useRef, useState } from "react";
import * as THREE from "three";
import { Stage, body, toScene, llToScene } from "./scene";
import { SERIES } from "./ui";

const RM = 1737.4;
type Props = {
  sats?: { id: string; r_mcmf_km: number[][] }[];
  index: number;                                          // time sample
  site?: { lat: number; lon: number } | null;
  grid?: { lat: number[]; lon: number[]; fraction: number[][] } | null;
  mask?: number;
};

const VIRIDIS = ["#440154", "#3b528b", "#21918c", "#5ec962", "#fde725"];
export const COVER_RAMP = `linear-gradient(90deg, ${VIRIDIS.join(",")})`;
function cover(f: number) {
  const x = Math.min(1, Math.max(0, f)) * (VIRIDIS.length - 1), i = Math.min(VIRIDIS.length - 2, Math.floor(x));
  return "#" + new THREE.Color(VIRIDIS[i]).lerp(new THREE.Color(VIRIDIS[i + 1]), x - i).getHexString();
}

function coverageTexture(grid: NonNullable<Props["grid"]>) {
  const w = 360, h = 180, cv = document.createElement("canvas");
  cv.width = w; cv.height = h;
  const ctx = cv.getContext("2d")!;
  const dLat = Math.abs(grid.lat[1] - grid.lat[0]) || 2, dLon = Math.abs(grid.lon[1] - grid.lon[0]) || 4;
  grid.lat.forEach((lat, i) => grid.lon.forEach((lon, j) => {
    const f = grid.fraction[i][j];
    ctx.globalAlpha = 0.55;
    ctx.fillStyle = cover(f);
    const l = ((lon + 180) % 360 + 360) % 360 - 180;
    ctx.fillRect(((l - dLon / 2 + 180) / 360) * w, ((90 - lat - dLat / 2) / 180) * h, (dLon / 360) * w + 0.6, (dLat / 180) * h + 0.6);
  }));
  const t = new THREE.CanvasTexture(cv);
  t.colorSpace = THREE.SRGBColorSpace;
  return t;
}

type View = "pole" | "orbits";
const VIEWS: Record<View, [THREE.Vector3, THREE.Vector3]> = {
  pole: [new THREE.Vector3(1.5, -3.6, 1.7), new THREE.Vector3(0, -0.55, 0)],
  orbits: [new THREE.Vector3(8.5, -1.5, 8.5), new THREE.Vector3(0, -1.3, 0)],
};
const UP = new THREE.Vector3(0, 1, 0);

export default function MoonGlobe({ sats, index, site, grid, mask = 10 }: Props) {
  const host = useRef<HTMLDivElement>(null);
  const label = useRef<HTMLSpanElement>(null);
  const stage = useRef<Stage>();
  const moving = useRef<{ dot: THREE.Mesh; link: THREE.Mesh }[]>([]);
  const ground = useRef<THREE.Vector3 | null>(null);
  const [view, setView] = useState<View>("orbits");

  useEffect(() => {
    const s = new Stage(host.current!);
    stage.current = s;
    s.stars();
    body(s, "/textures/moon.jpg", true);
    s.controls.minDistance = 1.3;
    s.controls.maxDistance = 40;
    s.frame = () => {
      const el = label.current, g = ground.current;
      if (!el) return;
      const facing = g && s.camera.position.clone().sub(g).dot(g) > 0;
      el.style.display = facing ? "" : "none";
      if (!facing) return;
      const p = g.clone().project(s.camera);
      el.style.transform = `translate(${((p.x + 1) / 2) * s.el.clientWidth + 10}px, ${((1 - p.y) / 2) * s.el.clientHeight - 8}px)`;
    };
    return () => s.dispose();
  }, []);

  useEffect(() => { stage.current!.view(...VIEWS[view]); }, [view]);

  useEffect(() => {
    const s = stage.current!, g = s.clear("cover");
    if (!grid) return;
    const m = new THREE.Mesh(new THREE.SphereGeometry(1.004, 96, 64),
      new THREE.MeshBasicMaterial({ map: coverageTexture(grid), transparent: true, depthWrite: false }));
    g.add(m);
  }, [grid]);

  useEffect(() => {
    const s = stage.current!, g = s.clear("orbits");
    sats?.forEach((sat, i) => s.line(g, sat.r_mcmf_km.map((p) => toScene(p, RM)), SERIES[i % SERIES.length], 1.4, 0.45));
  }, [sats]);

  // Build the moving objects once; each time step only moves them.
  useEffect(() => {
    const s = stage.current!, g = s.clear("now");
    ground.current = site ? llToScene(site.lat, site.lon, 1.01) : null;
    if (ground.current) s.dot(g, ground.current, "#ff5d73", 0.028);
    moving.current = (sats ?? []).map((_, i) => {
      const color = SERIES[i % SERIES.length];
      const dot = s.dot(g, new THREE.Vector3(), color, 0.06);
      const link = new THREE.Mesh(new THREE.CylinderGeometry(0.007, 0.007, 1, 6), new THREE.MeshBasicMaterial({ color }));
      g.add(link);
      return { dot, link };
    });
  }, [sats, site?.lat, site?.lon]); // eslint-disable-line

  useEffect(() => {
    const g = ground.current;
    moving.current.forEach(({ dot, link }, i) => {
      const sat = sats?.[i];
      if (!sat) return;
      const p = toScene(sat.r_mcmf_km[Math.min(index, sat.r_mcmf_km.length - 1)], RM);
      dot.position.copy(p);
      link.visible = false;
      if (!g) return;
      const d = p.clone().sub(g), length = d.length();
      d.divideScalar(length);
      if ((Math.asin(d.dot(g.clone().normalize())) * 180) / Math.PI < mask) return;
      link.visible = true;
      link.position.copy(g).addScaledVector(d, length / 2);
      link.quaternion.setFromUnitVectors(UP, d);
      link.scale.set(1, length, 1);
    });
  }, [sats, index, site?.lat, site?.lon, mask]); // eslint-disable-line

  return <>
    <div className="stage" ref={host} />
    <span className="pin-label" ref={label} style={{ display: "none" }}>rover site</span>
    <div className="views">
      <button className={view === "orbits" ? "on" : ""} onClick={() => { setView("orbits"); stage.current?.view(...VIEWS.orbits); }}>Whole orbits</button>
      <button className={view === "pole" ? "on" : ""} onClick={() => { setView("pole"); stage.current?.view(...VIEWS.pole); }}>South pole close-up</button>
    </div>
    {grid && <div className="colorbar low"><span>site in view of a relay: 0 %</span><i style={{ background: COVER_RAMP }} /><span>100 % of the time</span></div>}
  </>;
}
