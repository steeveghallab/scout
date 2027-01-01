import { mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";
import { DatabaseSync } from "node:sqlite";
import { NodeSqliteDialect } from "@better-auth/kysely-adapter/node-sqlite-dialect";
import { Kysely } from "kysely";
import { afterAll, describe, expect, it } from "vitest";
import type { JobsDb } from "./jobs";
import { profileNames, profileSearch, saveProfileSearch, viewerLanguage } from "./profiles";

const dir = mkdtempSync(join(tmpdir(), "scout-profiles-"));
const path = join(dir, "profiles.yaml");
writeFileSync(path, [
  "profiles:",
  "  colombiana:",
  "    viewer_language: ES",
  "    keywords: [administrativa, recepcionista]",
  "    locations: [\"Barcelona, Spain\", Remote]",
  "    nearby_km: 30",
  "    languages: [es]",
  "  SG:",
  "    keywords: [Product Ops]",
  "  other:",
  "    viewer_language: fr",
].join("\n"));

/** A database with the tables of SCHEMA of src/storage/db.py and one saved search, SG's. */
const file = new DatabaseSync(join(dir, "scout.db"));
file.exec(readFileSync(resolve(process.cwd(), "..", "src", "storage", "db.py"), "utf8").split('SCHEMA = """')[1].split('"""')[0]);
file.exec("INSERT INTO profile_search (profile, keywords, locations, nearby_km, languages, not_found) VALUES"
  + " ('SG', '[\"Product Owner\"]', '[\"Madridd, Spain\", \"Madrid, Spain\"]', NULL, '[\"en\", \"fr\"]', '[\"Madridd, Spain\"]')");
const db = new Kysely<JobsDb>({ dialect: new NodeSqliteDialect({ database: file }) });

afterAll(() => {
  file.close();
  rmSync(dir, { recursive: true, force: true });
});

describe("viewer language", () => {
  it("is the profile's viewer_language", () => {
    expect(viewerLanguage("colombiana", path)).toBe("es");
  });

  it("is en when the profile has none, has an unknown one, or is not in the file", () => {
    expect(viewerLanguage("SG", path)).toBe("en");
    expect(viewerLanguage("other", path)).toBe("en");
    expect(viewerLanguage("nobody", path)).toBe("en");
  });
});

describe("profile search", () => {
  it("is the profile's keywords, places, km and languages of the file when the database has none", async () => {
    expect(await profileSearch(db, "colombiana", path)).toEqual({
      keywords: ["administrativa", "recepcionista"], locations: ["Barcelona, Spain", "Remote"], nearbyKm: 30,
      languages: ["es"], notFound: [],
    });
  });

  it("is the profile's row of the database when it has one", async () => {
    expect(await profileSearch(db, "SG", path)).toEqual({
      keywords: ["Product Owner"], locations: ["Madridd, Spain", "Madrid, Spain"], nearbyKm: null, languages: ["en", "fr"],
      notFound: ["Madridd, Spain"],
    });
  });

  it("is empty lists and no km when the profile has none or is not in the file", async () => {
    expect(await profileSearch(db, "other", path)).toEqual({ keywords: [], locations: [], nearbyKm: null, languages: [], notFound: [] });
    expect(await profileSearch(db, "nobody", path)).toEqual({ keywords: [], locations: [], nearbyKm: null, languages: [], notFound: [] });
  });
});

describe("saving the search", () => {
  const search = { keywords: ["secretaria"], locations: ["Girona, Spain", "Remote"], nearbyKm: 10, languages: ["es", "ca"],
    notFound: [] };

  it("saves the person's own profile, read back as saved", async () => {
    await saveProfileSearch(db, ["colombiana"], "colombiana", search);
    expect(await profileSearch(db, "colombiana", path)).toEqual(search);
  });

  it("replaces a saved search, with no km, and clears the places the last run did not find", async () => {
    await saveProfileSearch(db, ["SG"], "SG", { ...search, nearbyKm: null });
    expect(await profileSearch(db, "SG", path)).toEqual({ ...search, nearbyKm: null });
  });

  it("saves any profile the admin sees", async () => {
    await saveProfileSearch(db, ["colombiana", "SG", "other"], "other", search);
    expect(await profileSearch(db, "other", path)).toEqual(search);
  });

  it("refuses another person's profile", async () => {
    await expect(saveProfileSearch(db, ["SG"], "nobody", search)).rejects.toThrow("not allowed");
    expect(await profileSearch(db, "nobody", path)).toEqual({ keywords: [], locations: [], nearbyKm: null, languages: [], notFound: [] });
  });

  it("refuses no keyword, no language, an unknown language and a km not a whole number above 0", async () => {
    for (const wrong of [{ keywords: [" "] }, { languages: [] }, { languages: ["es", "it"] }, { nearbyKm: 0 },
      { nearbyKm: 2.5 }]) {
      await expect(saveProfileSearch(db, ["nobody"], "nobody", { ...search, ...wrong })).rejects.toThrow();
    }
    expect(await profileSearch(db, "nobody", path)).toEqual({ keywords: [], locations: [], nearbyKm: null, languages: [], notFound: [] });
  });

  it("refuses a search with no city", async () => {
    for (const locations of [["Remote"], [], [" "]]) {
      await expect(saveProfileSearch(db, ["nobody"], "nobody", { ...search, locations })).rejects.toThrow("no city");
    }
    expect(await profileSearch(db, "nobody", path)).toEqual({ keywords: [], locations: [], nearbyKm: null, languages: [], notFound: [] });
  });

  it("drops empty and repeated lines", async () => {
    await saveProfileSearch(db, ["nobody"], "nobody",
      { ...search, keywords: [" secretaria ", "", "secretaria", "recepcionista"], locations: ["", "Girona, Spain", "Girona, Spain", "Remote"] });
    expect(await profileSearch(db, "nobody", path))
      .toEqual({ ...search, keywords: ["secretaria", "recepcionista"] });
  });
});

describe("profile names", () => {
  it("are the profiles of the file, in its order", () => {
    expect(profileNames(path)).toEqual(["colombiana", "SG", "other"]);
  });
});
