import { useEffect, useRef } from "react";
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

function coverageTexture(grid: NonNullable<Props["grid"]>) {
  const w = 360, h = 180, cv = document.createElement("canvas");
  cv.width = w; cv.height = h;
  const ctx = cv.getContext("2d")!;
  const dLat = Math.abs(grid.lat[1] - grid.lat[0]) || 2, dLon = Math.abs(grid.lon[1] - grid.lon[0]) || 4;
  grid.lat.forEach((lat, i) => grid.lon.forEach((lon, j) => {
    const f = grid.fraction[i][j];
    ctx.fillStyle = `hsla(${Math.round(f * 165)}, 85%, 52%, 0.45)`;
    const l = ((lon + 180) % 360 + 360) % 360 - 180;
    ctx.fillRect(((l - dLon / 2 + 180) / 360) * w, ((90 - lat - dLat / 2) / 180) * h, (dLon / 360) * w + 0.6, (dLat / 180) * h + 0.6);
  }));
  const t = new THREE.CanvasTexture(cv);
  t.colorSpace = THREE.SRGBColorSpace;
  return t;
}

export default function MoonGlobe({ sats, index, site, grid, mask = 10 }: Props) {
  const host = useRef<HTMLDivElement>(null);
  const stage = useRef<Stage>();

  useEffect(() => {
    const s = new Stage(host.current!);
    stage.current = s;
    s.stars();
    body(s, "/textures/moon.jpg", true);
    s.camera.position.set(8.5, -1.5, 8.5);
    s.controls.target.set(0, -1.3, 0);
    s.controls.minDistance = 1.3;
    s.controls.maxDistance = 40;
    return () => s.dispose();
  }, []);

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

  useEffect(() => {
    const s = stage.current!, g = s.clear("now");
    const ground = site ? llToScene(site.lat, site.lon, 1.01) : null;
    if (ground) s.dot(g, ground, "#ff5d73", 0.035);
    sats?.forEach((sat, i) => {
      const p = toScene(sat.r_mcmf_km[Math.min(index, sat.r_mcmf_km.length - 1)], RM);
      s.dot(g, p, SERIES[i % SERIES.length], 0.07);
      if (ground) {
        const d = p.clone().sub(ground).normalize();
        const el = (Math.asin(d.dot(ground.clone().normalize())) * 180) / Math.PI;
        if (el >= mask) s.line(g, [ground, p], SERIES[i % SERIES.length], 2.4);
      }
    });
  }, [sats, index, site?.lat, site?.lon, mask]); // eslint-disable-line

  return <div className="stage" ref={host} />;
}
