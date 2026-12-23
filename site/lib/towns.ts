// A place added to a search, checked against the town list (lib/towns.tsv.gz, written by scripts/make_town_list.py:
// the towns over 1,000 people of the run's place data) with the run's rules (src/discovery/places.py _point): the
// name, narrowed by the regions and countries its other parts name, places within SAME_PLACE_KM one place.
// next.config.ts ships the file to Vercel.
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { gunzipSync } from "node:zlib";
import type { ViewerLanguage } from "./profiles";

const TOWNS = resolve(process.cwd(), "lib", "towns.tsv.gz");
const SAME_PLACE_KM = 5;
const MAX_CHOICES = 5;
const LOCALE: Record<ViewerLanguage, string> = { en: "en-US", es: "es-ES" };

type Town = { name: string; cc: string; admin1: string; pop: number; lat: number; lon: number };
export type Towns = {
  byName: Map<string, Town[]>; byCountry: Map<string, Town[]>; all: Town[];
  countries: Map<string, Set<string>>; regions: Map<string, Set<string>>;
  countryName: Map<string, string>; regionName: Map<string, string>;
};
/** found: the list names one place; else `several` places share the name, or none does, and the texts to pick from. */
export type PlaceCheck = { found: true } | { found: false; several: boolean; choices: string[] };

const add = <K, V>(map: Map<K, V[]>, key: K, value: V) => { const list = map.get(key); if (list) list.push(value); else map.set(key, [value]); };
const addTo = (map: Map<string, Set<string>>, key: string, value: string) => { (map.get(key) ?? map.set(key, new Set()).get(key)!).add(value); };

let cached: Towns | undefined;

/** The town list, read once. */
export function readTowns(path = TOWNS): Towns {
  if (path === TOWNS && cached) return cached;
  const towns: Towns = { byName: new Map(), byCountry: new Map(), all: [], countries: new Map(), regions: new Map(),
    countryName: new Map(), regionName: new Map() };
  for (const line of gunzipSync(readFileSync(/*turbopackIgnore: true*/ path)).toString("utf8").split("\n")) {
    const cols = line.split("\t");
    if (cols[0] === "T") {
      const town = { name: cols[1], cc: cols[2], admin1: cols[3], pop: Number(cols[4]), lat: Number(cols[5]), lon: Number(cols[6]) };
      add(towns.byName, town.name, town);
      add(towns.byCountry, town.cc, town);
      towns.all.push(town);
    } else if (cols[0] === "C") addTo(towns.countries, cols[1], cols[2]);
    else if (cols[0] === "R") addTo(towns.regions, cols[1], `${cols[2]}|${cols[3]}`);
    else if (cols[0] === "CN") towns.countryName.set(cols[1], cols[2]);
    else if (cols[0] === "RN") towns.regionName.set(`${cols[1]}|${cols[2]}`, cols[3]);
  }
  if (path === TOWNS) cached = towns;
  return towns;
}

/** As places.py _fold: lowercase, "ß" read as "ss", accents removed, curly apostrophe made straight, a flag emoji removed. */
export function fold(text: string): string {
  return text.replace(/’/g, "'").normalize("NFKD").replace(/[\u{1F1E6}-\u{1F1FF}]{2}/gu, "")
    .replace(/\p{M}/gu, "").toLowerCase().replace(/ß/g, "ss").split(/\s+/).filter(Boolean).join(" ");
}

function km(a: Town, b: Town): number {
  const rad = Math.PI / 180;
  const h = Math.sin((b.lat - a.lat) * rad / 2) ** 2
    + Math.cos(a.lat * rad) * Math.cos(b.lat * rad) * Math.sin((b.lon - a.lon) * rad / 2) ** 2;
  return 6371 * 2 * Math.asin(Math.sqrt(h));
}

/** The countries and the regions ("cc|admin1") the parts name; null when a part names neither. */
function named(towns: Towns, parts: string[]): { countries: Set<string>; regions: Set<string> } | null {
  const countries = new Set<string>(), regions = new Set<string>();
  for (const part of parts) {
    const inCountries = towns.countries.get(fold(part)), inRegions = towns.regions.get(fold(part));
    if (!inCountries && !inRegions) return null;
    inCountries?.forEach((cc) => countries.add(cc));
    inRegions?.forEach((r) => regions.add(r));
  }
  return { countries, regions };
}

/** The towns `text` ("Town, Region, Country") names, most people first; null when a part after the town names nothing. */
function placesOf(towns: Towns, text: string): Town[] | null {
  const [place, ...rest] = text.split(",").map((p) => p.trim());
  const scope = named(towns, rest);
  if (!scope) return null;
  const found = (towns.byName.get(fold(place)) ?? [])
    .filter((t) => (!scope.regions.size || scope.regions.has(`${t.cc}|${t.admin1}`)) && (!scope.countries.size || scope.countries.has(t.cc)))
    .sort((a, b) => b.pop - a.pop);
  return found.length && found.every((t) => km(t, found[0]) <= SAME_PLACE_KM) ? found.slice(0, 1) : found;
}

/** `town` written so that the list names it alone: "Town, Country", else "Town, Region, Country"; null when neither does. */
function written(towns: Towns, town: Town, shown: string, lang: ViewerLanguage): string | null {
  const local = new Intl.DisplayNames([LOCALE[lang]], { type: "region" }).of(town.cc);
  const country = local && towns.countries.get(fold(local))?.has(town.cc) ? local : towns.countryName.get(town.cc);
  const region = towns.regionName.get(`${town.cc}|${town.admin1}`);
  for (const text of [`${shown}, ${country}`, `${shown}, ${region}, ${country}`]) {
    const found = placesOf(towns, text);
    if (country && !text.includes("undefined") && found?.length === 1 && found[0] === town) return text;
  }
  return null;
}

/** A folded name in capitals: "sao paulo" → "Sao Paulo". */
const capitals = (name: string) => name.replace(/(^|[\s-])(\S)/g, (_, sep: string, c: string) => sep + c.toUpperCase());

/** Edits from `a` to `b`, or more than `max` once over it. */
function edits(a: string, b: string, max: number): number {
  if (Math.abs(a.length - b.length) > max) return max + 1;
  let row = Array.from({ length: b.length + 1 }, (_, j) => j);
  for (let i = 1; i <= a.length; i++) {
    const next = [i];
    for (let j = 1; j <= b.length; j++) {
      next[j] = Math.min(row[j] + 1, next[j - 1] + 1, row[j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1));
    }
    if (Math.min(...next) > max) return max + 1;
    row = next;
  }
  return row[b.length];
}

/** Whether the list names `text` once; else the places it names, or the nearest spellings (in the regions and
 * countries it names), each written so that the list names it alone, at most MAX_CHOICES. */
export function checkPlace(towns: Towns, text: string, lang: ViewerLanguage): PlaceCheck {
  const [place, ...rest] = text.split(",").map((p) => p.trim());
  const found = placesOf(towns, text);
  if (found?.length === 1) return { found: true };
  const unique = (list: (string | null)[]) => [...new Set(list.filter((c): c is string => c !== null))].slice(0, MAX_CHOICES);
  if (found && found.length > 1) return { found: false, several: true, choices: unique(found.map((t) => written(towns, t, place, lang))) };
  const wanted = fold(place), max = wanted.length <= 4 ? 1 : 2;
  const scope = named(towns, rest);
  const pool = scope?.countries.size ? [...scope.countries].flatMap((cc) => towns.byCountry.get(cc) ?? [])
    : scope?.regions.size ? [...scope.regions].flatMap((r) => towns.byCountry.get(r.split("|")[0]) ?? []) : towns.all;
  const near = pool
    .filter((t) => !scope?.regions.size || scope.regions.has(`${t.cc}|${t.admin1}`))
    .map((t) => ({ t, d: edits(wanted, t.name, max) })).filter(({ d }) => d <= max)
    .sort((a, b) => a.d - b.d || b.t.pop - a.t.pop);
  return { found: false, several: false, choices: unique(near.map(({ t }) => written(towns, t, capitals(t.name), lang))) };
}
