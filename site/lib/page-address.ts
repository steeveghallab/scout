// The jobs page's address, written by the page (app/page.tsx) and its table (app/jobs/jobs-table.tsx).

/** The address of `profile`'s jobs (null: the person's own), with the jobs not seen lately (`old`) and those found too far (`far`). */
export function pageAddress(profile: string | null, old: boolean, far: boolean): string {
  const params = new URLSearchParams();
  if (profile !== null) params.set("profile", profile);
  if (old) params.set("old", "1");
  if (far) params.set("far", "1");
  const query = params.toString();
  return query ? `/?${query}` : "/";
}
