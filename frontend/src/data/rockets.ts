/** Published figures only. Presets are approximations for this simplified model, not manufacturer data sheets. */
export const PRESETS: { id: string; label: string; note: string; sources: [string, string][]; vehicle: any }[] = [
  { id: "falcon9", label: "Falcon 9 (approx.)",
    note: "Stage masses, thrust and Isp as published (sources differ on stage 2 thrust: 934 or 981 kN; we use 934). Sea-level stage 1 thrust, one constant Isp per stage, expendable flight; the 15 t payload is our choice.",
    sources: [["Wevolver spec sheet", "https://wevolver.com/specs/falcon-9-v12-or-full-thrust-block-5"], ["Wikipedia: Falcon 9 (second-stage thrust, fairing mass)", "https://en.wikipedia.org/wiki/Falcon_9"]],
    vehicle: { name: "Falcon 9 (approximate)", payload_kg: 15000, fairing_kg: 1900, fairing_jettison_alt_km: 110, diameter_m: 3.7, stages: [
      { name: "Stage 1", dry_kg: 25600, prop_kg: 395700, thrust_kN: 7607, isp_s: 283, engines: 9, density_kgm3: 1030 },
      { name: "Stage 2", dry_kg: 3900, prop_kg: 92670, thrust_kN: 934, isp_s: 348, engines: 1, density_kgm3: 1030 }] } },
  { id: "saturnv", label: "Saturn V (approx.)",
    note: "Stage masses are published gross minus empty. Stage 1 uses the quoted minimum sea-level Isp for its whole burn; 43.5 t is the Apollo spacecraft mass. Propellant densities are our round values.",
    sources: [["Wikipedia: Saturn V", "https://en.wikipedia.org/wiki/Saturn_V"]],
    vehicle: { name: "Saturn V (approximate)", payload_kg: 43500, fairing_kg: 0, fairing_jettison_alt_km: 110, diameter_m: 10.1, stages: [
      { name: "S-IC", dry_kg: 137440, prop_kg: 2076500, thrust_kN: 33360, isp_s: 260, engines: 5, density_kgm3: 1030 },
      { name: "S-II", dry_kg: 43090, prop_kg: 427280, thrust_kN: 4448, isp_s: 424, engines: 5, density_kgm3: 360 },
      { name: "S-IVB", dry_kg: 15240, prop_kg: 105230, thrust_kN: 1001, isp_s: 424, engines: 1, density_kgm3: 360 }] } },
];

/** Overall heights in metres for the scale silhouettes. */
export const REAL_ROCKETS = [
  { name: "Electron", h: 18, d: 1.2, url: "https://en.wikipedia.org/wiki/Rocket_Lab_Electron" },
  { name: "Vikram-1", h: 24, d: 1.7, url: "https://en.wikipedia.org/wiki/Vikram-1" },
  { name: "LVM3", h: 43.4, d: 4, url: "https://en.wikipedia.org/wiki/LVM3" },
  { name: "Falcon 9", h: 70, d: 3.7, url: "https://en.wikipedia.org/wiki/Falcon_9_Full_Thrust" },
  { name: "Saturn V", h: 110.6, d: 10.1, url: "https://en.wikipedia.org/wiki/Saturn_V" },
];
