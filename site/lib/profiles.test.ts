import { mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { afterAll, describe, expect, it } from "vitest";
import { profileNames, profileSearch, viewerLanguage } from "./profiles";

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

afterAll(() => rmSync(dir, { recursive: true, force: true }));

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
  it("is the profile's keywords, places, km and languages", () => {
    expect(profileSearch("colombiana", path)).toEqual({
      keywords: ["administrativa", "recepcionista"], locations: ["Barcelona, Spain", "Remote"], nearbyKm: 30,
      languages: ["es"],
    });
  });

  it("is empty lists and no km when the profile has none or is not in the file", () => {
    expect(profileSearch("other", path)).toEqual({ keywords: [], locations: [], nearbyKm: null, languages: [] });
    expect(profileSearch("nobody", path)).toEqual({ keywords: [], locations: [], nearbyKm: null, languages: [] });
  });
});

describe("profile names", () => {
  it("are the profiles of the file, in its order", () => {
    expect(profileNames(path)).toEqual(["colombiana", "SG", "other"]);
  });
});
