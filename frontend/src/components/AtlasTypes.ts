export type Mission = {
  id: string; name: string; date: string; country: string; agency: string; type: string; outcome: string;
  summary: string; source: string; commercial?: boolean; check?: "checked" | "partial"; checked_note?: string; disputed?: string; lat?: number; lon?: number; site?: string; approx?: boolean;
};
export type Discovery = { title: string; year: number; mission: string; text: string; source: string; lat?: number; lon?: number; site?: string; check?: "checked" | "partial" };
export type Track = { t0: number; step_s: number; period_s?: number; xyz: number[][] };
export type Craft = { id: string; name: string; country: string; color: string; note: string; source: string; method: "ephemeris" | "approximate" | "not drawn"; track?: Track };

export const GROUPS: [string, string][] = [
  ["USA", "#56B4E9"], ["USSR / Russia", "#F0654A"], ["China", "#F0E442"], ["India", "#FF9F1C"], ["Japan", "#E58FC1"], ["Others", "#2FD3A0"],
];
export const group = (country: string) =>
  country === "USSR" || country === "Russia" ? "USSR / Russia" : GROUPS.some(([g]) => g === country) ? country : "Others";
export const colorOf = (country: string) => GROUPS.find(([g]) => g === group(country))![1];

/** Year as a fraction; year-only (planned) dates sit mid-year. */
export const yearOf = (date: string) => {
  if (date.length === 4) return Number(date) + 0.5;
  const y = Number(date.slice(0, 4));
  return y + (Date.parse(date) - Date.UTC(y, 0, 1)) / (366 * 864e5);
};
export const niceDate = (date: string) =>
  date.length === 4 ? `${date}${Number(date) > 2026 ? " (planned)" : ""}` : new Date(date).toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" });
export const coords = (lat: number, lon: number) =>
  `${Math.abs(lat).toFixed(2)}° ${lat >= 0 ? "N" : "S"}, ${Math.abs(lon).toFixed(2)}° ${lon >= 0 ? "E" : "W"}`;
