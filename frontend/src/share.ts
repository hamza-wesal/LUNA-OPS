/** Rover settings in the page address. Only differences from the defaults are stored, and a link is
 * read strictly: unknown keys are ignored and anything of the wrong type is dropped. */
export function toLink(value: any, defaults: any): string {
  const diff: any = {};
  for (const k of Object.keys(defaults)) if (JSON.stringify(value[k]) !== JSON.stringify(defaults[k])) diff[k] = value[k];
  return Object.keys(diff).length ? `#/rover?s=${encodeURIComponent(JSON.stringify(diff))}` : "#/rover";
}

export function fromLink(hash: string, defaults: any): { value: any; error?: string } {
  const raw = new URLSearchParams(hash.split("?")[1] ?? "").get("s");
  const value = structuredClone(defaults);
  if (!raw) return { value };
  const num = (v: unknown) => typeof v === "number" && Number.isFinite(v);
  try {
    const diff = JSON.parse(raw);
    for (const [k, v] of Object.entries<any>(diff)) {
      if (!Object.prototype.hasOwnProperty.call(defaults, k)) continue;
      if (k === "start" || k === "goal") { if (Array.isArray(v) && v.length === 2 && v.every((x) => num(x) && x >= 0 && x <= 1)) value[k] = v; }
      else if (k === "weights") { for (const w of Object.keys(value.weights)) if (num(v?.[w])) value.weights[w] = v[w]; }
      else if (num(v) && num(defaults[k])) value[k] = v;
    }
    return { value };
  } catch {
    return { value: structuredClone(defaults), error: "The settings in this link could not be read, so the defaults are shown." };
  }
}
