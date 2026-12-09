import { useEffect, useState } from "react";

async function handle(r: Response) {
  if (!r.ok) {
    let detail = r.statusText;
    try { detail = (await r.json()).detail ?? detail; } catch { /* non-JSON error */ }
    throw new Error(typeof detail === "string" ? detail : JSON.stringify(detail));
  }
  return r.json();
}
export const get = (url: string): Promise<any> => fetch(url).then(handle);
export const post = (url: string, body: unknown = {}): Promise<any> =>
  fetch(url, { method: "POST", headers: { "Content-Type": "application/json", "X-LUNA-OPS": "1" }, body: JSON.stringify(body) }).then(handle);

const cache = new Map<string, Promise<any>>();
/** GET once per session (catalogue tables, mission chain, terrain). */
export function cached(url: string): Promise<any> {
  if (!cache.has(url)) cache.set(url, get(url).catch((e) => { cache.delete(url); throw e; }));
  return cache.get(url)!;
}
export const clearCache = () => cache.clear();

export function useAsync<T = any>(fn: () => Promise<T>, deps: unknown[]) {
  const [state, setState] = useState<{ data?: T; error?: string; loading: boolean }>({ loading: true });
  useEffect(() => {
    let live = true;
    setState((s) => ({ ...s, loading: true, error: undefined }));
    fn().then((data) => live && setState({ data, loading: false }))
      .catch((e) => live && setState({ error: e.message, loading: false }));
    return () => { live = false; };
  }, deps); // eslint-disable-line
  return state;
}

export const fmt = (v: any, d = 1) =>
  v === null || v === undefined || Number.isNaN(v) ? "—" : typeof v === "number"
    ? v.toLocaleString("en-US", { maximumFractionDigits: d, minimumFractionDigits: d }) : String(v);
export const hms = (s: number) => `${Math.floor(s / 3600)}h ${Math.floor((s % 3600) / 60)}m`;
export const shortUtc = (s?: string | null) => (s ? s.replace("T", " ").replace(/(\.\d+)?(Z|\+00:00)$/, "") + " UTC" : "—");
