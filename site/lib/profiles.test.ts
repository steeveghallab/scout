import { mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { afterAll, describe, expect, it } from "vitest";
import { viewerLanguage } from "./profiles";

const dir = mkdtempSync(join(tmpdir(), "scout-profiles-"));
const path = join(dir, "profiles.yaml");
writeFileSync(path, [
  "profiles:",
  "  colombiana:",
  "    viewer_language: ES",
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
