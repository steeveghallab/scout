// A search has at least one city (docs/requirements.md §6 19). Read by the jobs page and by saveProfileSearch of
// lib/profiles.ts.

/** True when `locations` holds a place other than Remote. */
export function hasCity(locations: string[]): boolean {
  return locations.some((place) => place.trim() !== "" && place.trim() !== "Remote");
}
