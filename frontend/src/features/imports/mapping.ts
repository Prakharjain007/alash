/** Pure logic for the import wizard's column step, kept apart from the UI so it can be tested. */

export type ImportMode = "clients" | "bookings";
/** Field key → 0-based column, or null when the studio leaves the field out. */
export type Mapping = Record<string, number | null>;
/** What is remembered between imports: field key → the column heading it was matched to. */
export type SavedMapping = Record<string, string>;

const norm = (s: string) => s.toLowerCase().replace(/[^a-z0-9]/g, "");

/** The fields a mode cannot go on without: a client name, or for bookings a name or a mobile. */
export function mappingProblem(mode: ImportMode, mapping: Mapping): string | null {
  const has = (k: string) => mapping[k] != null;
  if (mode === "clients" && !has("full_name")) return "Choose the column that holds the client's name.";
  if (mode === "bookings" && !has("full_name") && !has("phone"))
    return "Choose the column with the client's name or mobile, so each booking has a client.";
  const dup = duplicateColumns(mapping);
  if (dup.length > 0) return "One column is chosen for two fields. Pick a different column for one of them.";
  return null;
}

/** Column numbers chosen for more than one field. */
export function duplicateColumns(mapping: Mapping): number[] {
  const seen = new Set<number>();
  const dup = new Set<number>();
  for (const col of Object.values(mapping)) {
    if (col == null) continue;
    if (seen.has(col)) dup.add(col);
    seen.add(col);
  }
  return [...dup];
}

/** The mapping the server accepts: left-out fields are dropped. */
export function toRequest(mapping: Mapping): string {
  return JSON.stringify(Object.fromEntries(Object.entries(mapping).filter(([, v]) => v != null)));
}

/** Remembers the headings chosen, so the same sheet maps itself next time (even if columns move). */
export function toSaved(mapping: Mapping, headers: string[]): SavedMapping {
  const out: SavedMapping = {};
  for (const [key, col] of Object.entries(mapping)) {
    if (col != null && headers[col]) out[key] = headers[col];
  }
  return out;
}

/**
 * Starts from the server's guess and lets a remembered choice win when its heading is still in the file.
 * A column taken by a remembered field is taken away from the guess for another field.
 */
export function applySaved(
  suggested: Mapping,
  saved: SavedMapping | null,
  headers: string[],
  keys: string[],
): Mapping {
  const result: Mapping = {};
  for (const k of keys) result[k] = suggested[k] ?? null;
  if (!saved) return result;
  const taken = new Set<number>();
  const fromSaved: Mapping = {};
  for (const [key, heading] of Object.entries(saved)) {
    if (!keys.includes(key)) continue;
    const col = headers.findIndex((h, i) => norm(h) === norm(heading) && !taken.has(i));
    if (col >= 0) {
      fromSaved[key] = col;
      taken.add(col);
    }
  }
  for (const k of keys) {
    if (k in fromSaved) result[k] = fromSaved[k];
    else if (result[k] != null && taken.has(result[k] as number)) result[k] = null;
  }
  return result;
}

export const savedKey = (studioId: string, mode: ImportMode) => `slate.import-mapping.${studioId}.${mode}`;

export function loadSaved(studioId: string, mode: ImportMode): SavedMapping | null {
  try {
    const raw = window.localStorage.getItem(savedKey(studioId, mode));
    return raw ? (JSON.parse(raw) as SavedMapping) : null;
  } catch {
    return null;
  }
}

export function storeSaved(studioId: string, mode: ImportMode, saved: SavedMapping): void {
  try {
    window.localStorage.setItem(savedKey(studioId, mode), JSON.stringify(saved));
  } catch {
    /* private mode or full storage: the mapping is simply not remembered */
  }
}
