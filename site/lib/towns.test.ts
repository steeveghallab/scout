import { describe, expect, it } from "vitest";
import { checkPlace, readTowns } from "./towns";

// The town list as committed (scripts/make_town_list.py).
const towns = readTowns();

describe("checkPlace", () => {
  it("adds a place the list names once", () => {
    expect(checkPlace(towns, "Girona, Spain", "en")).toEqual({ found: true });
    expect(checkPlace(towns, "Paris, Texas, United States", "en")).toEqual({ found: true });
  });

  it("reads ß as ss, as the run does", () => {
    for (const town of ["Großbeeren", "Grossbeeren", "GROẞBEEREN", "Gießen"]) {
      expect(checkPlace(towns, `${town}, Germany`, "en")).toEqual({ found: true });
    }
  });

  it("offers the nearest spellings in the country typed", () => {
    const check = checkPlace(towns, "Barcelonaa, Spain", "en");
    expect(check.found).toBe(false);
    expect(!check.found && check.several).toBe(false);
    expect(!check.found && check.choices[0]).toBe("Barcelona, Spain");
  });

  it("lists the places a shared name names, the biggest first, each named once", () => {
    const check = checkPlace(towns, "Barcelona", "en");
    expect(check.found).toBe(false);
    expect(!check.found && check.several).toBe(true);
    expect(!check.found && check.choices.slice(0, 2)).toEqual(["Barcelona, Spain", "Barcelona, Venezuela"]);
    for (const choice of !check.found ? check.choices : []) expect(checkPlace(towns, choice, "en")).toEqual({ found: true });
  });

  it("adds the region when the country holds several", () => {
    const check = checkPlace(towns, "Paris, United States", "en");
    expect(!check.found && check.choices).toContain("Paris, Texas, United States");
  });

  it("names the country in the page's language when the run reads it", () => {
    const check = checkPlace(towns, "Barcelona", "es");
    expect(!check.found && check.choices[0]).toBe("Barcelona, España");
  });

  it("offers nothing for a name far from every town", () => {
    expect(checkPlace(towns, "Xqzvwk, Spain", "en")).toEqual({ found: false, several: false, choices: [] });
  });
});
