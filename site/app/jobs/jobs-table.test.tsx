import { readFileSync } from "node:fs";
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { Run } from "../../lib/github";
import type { Job } from "../../lib/jobs";

const { push, refresh, searchKeyword, openDescription, setJobStage, startRun, runOf, saveSearch, checkPlace } = vi.hoisted(() => ({
  push: vi.fn(), refresh: vi.fn(), searchKeyword: vi.fn(), openDescription: vi.fn(), setJobStage: vi.fn(), saveSearch: vi.fn(),
  startRun: vi.fn(), runOf: vi.fn(async (): Promise<Run | null> => null), checkPlace: vi.fn(),
}));
vi.mock("./actions", () => ({ searchKeyword, openDescription, setJobStage, startRun, runOf, saveSearch, checkPlace }));
vi.mock("next/navigation", () => ({ useRouter: () => ({ push, refresh }) }));
vi.mock("../../lib/auth-client", () => ({ authClient: { signOut: vi.fn() } }));

import { JobsTable } from "./jobs-table";

afterEach(() => {
  cleanup();
  vi.clearAllMocks();
});

function job(fields: Partial<Job>): Job {
  return {
    id: 0, source: null, title: null, company_name: null, company_domain: null, url: "https://jobs.test/x", location: null,
    remote: false, salary_min: null, salary_max: null, salary_currency: null, posting_language: null,
    date_posted: null, date_found: null, tags: [], has_description: false, modes: ["unknown"], apply_url: null, links: [], too_far: null, mode_words: null,
    profile: "SG_test",
    stage: "Saved", notes: null, last_seen_at: "2026-11-30T06:00:00.000000+00:00", ...fields,
  };
}

const JOBS = [
  job({
    id: 1, source: "greenhouse", title: "Product Ops Lead", company_name: "Acme", location: "Barcelona, Spain", remote: true,
    salary_min: 50000, salary_max: 60000, salary_currency: "EUR", stage: "Applied",
    date_posted: "2026-11-20T00:00:00", date_found: "2026-11-25", tags: ["republished"],
    has_description: true, modes: ["remote", "hybrid"], last_seen_at: "2026-11-29T06:00:00.000000+00:00",
  }),
  job({
    id: 2, source: "weworkremotely", title: "Scrum Master", company_name: "Beta", location: "Madrid", date_found: "2026-11-28",
    has_description: true, modes: ["onsite"],
  }),
  job({ id: 3, title: "Agile Coach", company_name: "Gamma", location: "Remote", salary_min: 40000, date_found: "2026-11-10" }),
];

function show(lang: "en" | "es" = "en", withOld = false, profiles = ["SG_test"], withFar = false, jobs = JOBS) {
  render(<JobsTable jobs={jobs} profile="SG_test" profiles={profiles} lang={lang} withOld={withOld} withFar={withFar} />);
}

const SEARCH = {
  keywords: ["administrativa", "recepcionista"], locations: ["Barcelona, Spain", "Remote"], nearbyKm: 30,
  languages: ["es"], notFound: [] as string[],
};

function showSearch(lang: "en" | "es" = "en", search = SEARCH) {
  render(<JobsTable jobs={JOBS} profile="colombiana" profiles={["colombiana"]} lang={lang} withOld={false} withFar={false}
    profileSearch={search} />);
}

/** The lines of the search list `name` (Jobs searched / Where), as shown. */
const lines = (name: string) => [...screen.getByRole("list", { name }).querySelectorAll("li span")].map((li) => li.textContent);

const titles = () => screen.queryAllByRole("link").map((a) => a.textContent);
const count = () => screen.getByTestId("count").textContent;
const set = (label: string, value: string) => fireEvent.change(screen.getByLabelText(label), { target: { value } });
/** The closed box of the filter `name` (Stage / Work mode), and its tick box `option` once it is open. */
const box = (name: string) => screen.getByRole("button", { name: new RegExp(`^${name}:`) });
const option = (name: string, label: string) =>
  within(screen.getByRole("group", { name })).getByLabelText(label) as HTMLInputElement;

describe("profile search", () => {
  it("shows the profile's jobs and places one per line, Remote, km and languages, in a form", () => {
    showSearch();
    expect(lines("Jobs searched")).toEqual(["administrativa", "recepcionista"]);
    expect(lines("Where")).toEqual(["Barcelona, Spain"]);
    expect((screen.getByLabelText("Remote") as HTMLInputElement).checked).toBe(true);
    expect((screen.getByLabelText("km around the places") as HTMLInputElement).value).toBe("30");
    expect((screen.getByLabelText("Spanish") as HTMLInputElement).checked).toBe(true);
    expect((screen.getByLabelText("Catalan") as HTMLInputElement).checked).toBe(false);
  });

  it("is in the profile's viewer language", () => {
    showSearch("es");
    expect(screen.getByRole("list", { name: "Empleos buscados" })).toBeTruthy();
    expect(screen.getByRole("list", { name: "Dónde" })).toBeTruthy();
    expect(screen.getByLabelText("Remoto")).toBeTruthy();
    expect(screen.getByLabelText("español")).toBeTruthy();
    expect(screen.getByRole("button", { name: "Guardar la búsqueda" })).toBeTruthy();
  });

  it("adds and removes lines, keeps the others, and sends the search when saved", async () => {
    saveSearch.mockResolvedValue(undefined);
    showSearch();
    set("New job", "secretaria");
    fireEvent.click(screen.getByRole("button", { name: "Add job" }));
    fireEvent.click(screen.getByRole("button", { name: "Remove administrativa" }));
    checkPlace.mockResolvedValue({ found: true });
    set("New place", "Girona, Spain");
    fireEvent.click(screen.getByRole("button", { name: "Add place" }));
    await waitFor(() => expect(lines("Where")).toEqual(["Barcelona, Spain", "Girona, Spain"]));
    expect(checkPlace).toHaveBeenCalledWith("Girona, Spain", "en");
    fireEvent.click(screen.getByLabelText("Remote"));
    set("km around the places", "");
    fireEvent.click(screen.getByLabelText("Catalan"));
    expect(lines("Jobs searched")).toEqual(["recepcionista", "secretaria"]);
    fireEvent.click(screen.getByRole("button", { name: "Save the search" }));
    await waitFor(() => expect(refresh).toHaveBeenCalled());
    expect(saveSearch).toHaveBeenCalledWith("colombiana", {
      keywords: ["recepcionista", "secretaria"], locations: ["Barcelona, Spain", "Girona, Spain"], nearbyKm: null,
      languages: ["es", "ca"],
    });
    expect(screen.getByText("Search saved")).toBeTruthy();
  });

  it("marks each place the last run did not find, in the profile's viewer language", () => {
    const search = { ...SEARCH, locations: ["Barcelonaa, Spain", "Barcelona, Spain", "Remote"], notFound: ["Barcelonaa, Spain"] };
    showSearch("en", search);
    expect(lines("Where")).toEqual(["Barcelonaa, Spain", "Barcelona, Spain"]);
    const marks = screen.getAllByText("not found: write it as City, Country");
    expect(marks.map((mark) => mark.closest("li")?.querySelector("span")?.textContent)).toEqual(["Barcelonaa, Spain"]);
    cleanup();
    showSearch("es", search);
    expect(screen.getAllByText("no encontrado: escríbelo como Ciudad, País")).toHaveLength(1);
  });

  it("lists the places the town list offers for a place it does not name once, and a click adds one", async () => {
    checkPlace.mockResolvedValue({ found: false, several: false, choices: ["Barcelona, Spain"] });
    showSearch("en", { ...SEARCH, locations: ["Girona, Spain"] });
    set("New place", "Barcelonaa, Spain");
    fireEvent.click(screen.getByRole("button", { name: "Add place" }));
    expect(await screen.findByText("Barcelonaa, Spain: is not a known place. Did you mean:")).toBeTruthy();
    expect(lines("Where")).toEqual(["Girona, Spain"]);
    expect(screen.getByRole("button", { name: "Add anyway" })).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Barcelona, Spain" }));
    expect(lines("Where")).toEqual(["Girona, Spain", "Barcelona, Spain"]);
    expect(screen.queryByText(/is not a known place/)).toBeNull();
  });

  it("lists the places a shared name names, in the profile's viewer language", async () => {
    checkPlace.mockResolvedValue({ found: false, several: true, choices: ["Barcelona, España", "Barcelona, Venezuela"] });
    showSearch("es");
    set("Nuevo lugar", "Barcelona");
    fireEvent.click(screen.getByRole("button", { name: "Añadir lugar" }));
    expect(await screen.findByText("Barcelona: nombra varios lugares, elige uno:")).toBeTruthy();
    expect(checkPlace).toHaveBeenCalledWith("Barcelona", "es");
    expect(screen.queryByRole("button", { name: "Añadir de todos modos" })).toBeNull();
    expect(screen.getByRole("button", { name: "Barcelona, Venezuela" })).toBeTruthy();
  });

  it("adds a place the town list does not hold only after a click on Add anyway", async () => {
    checkPlace.mockResolvedValue({ found: false, several: false, choices: [] });
    showSearch();
    set("New place", "Vilanoveta, Spain");
    fireEvent.click(screen.getByRole("button", { name: "Add place" }));
    expect(await screen.findByText("Vilanoveta, Spain: is not in the town list (over 1,000 people).")).toBeTruthy();
    expect(lines("Where")).toEqual(["Barcelona, Spain"]);
    fireEvent.click(screen.getByRole("button", { name: "Add anyway" }));
    expect(lines("Where")).toEqual(["Barcelona, Spain", "Vilanoveta, Spain"]);
  });

  it("cannot remove the last job, the last place or the last language", () => {
    showSearch();
    fireEvent.click(screen.getByRole("button", { name: "Remove administrativa" }));
    expect((screen.getByRole("button", { name: "Remove recepcionista" }) as HTMLButtonElement).disabled).toBe(true);
    expect((screen.getByRole("button", { name: "Remove Barcelona, Spain" }) as HTMLButtonElement).disabled).toBe(true);
    expect((screen.getByLabelText("Spanish") as HTMLInputElement).disabled).toBe(true);
  });

  it("refuses to save a search with no city, in the profile's viewer language", async () => {
    showSearch("en", { ...SEARCH, locations: ["Remote"] });
    fireEvent.click(screen.getByRole("button", { name: "Save the search" }));
    expect(await screen.findByText("Add at least one city")).toBeTruthy();
    expect(saveSearch).not.toHaveBeenCalled();
    cleanup();
    showSearch("es", { ...SEARCH, locations: [] });
    fireEvent.click(screen.getByRole("button", { name: "Guardar la búsqueda" }));
    expect(await screen.findByText("Añade al menos una ciudad")).toBeTruthy();
    expect(saveSearch).not.toHaveBeenCalled();
  });

  it("says so when the search is refused", async () => {
    saveSearch.mockRejectedValue(new Error("refused"));
    showSearch();
    fireEvent.click(screen.getByRole("button", { name: "Save the search" }));
    expect(await screen.findByText("The search could not be saved")).toBeTruthy();
    expect(refresh).not.toHaveBeenCalled();
  });

  it("is not shown when the page has no search", () => {
    show();
    expect(screen.queryByTestId("search")).toBeNull();
  });
});

describe("jobs table", () => {
  it("shows the viewer's columns, the last-seen date, newest found first, and the count", () => {
    show();
    expect(screen.getAllByRole("columnheader").map((th) => th.textContent?.replace(/ [▲▼]$/, ""))).toEqual(
      ["Title", "Company", "Source", "Location", "Salary", "Stage", "Published", "Found", "Last seen"],
    );
    expect(titles()).toEqual(["Scrum Master", "Product Ops Lead", "Agile Coach"]);
    expect(count()).toBe("3 of 3 jobs");
    const first = screen.getAllByRole("row")[2];
    expect(first.textContent).toContain("50,000–60,000 EUR");
    expect(first.textContent).toContain("2026-11-20");
    expect(first.textContent).toContain("2026-11-29");
  });

  it("each row shows its job's source, and a click on Source sorts by it", () => {
    show();
    expect(screen.getByText("Scrum Master").closest("tr")?.querySelector('[data-label="Source"]')?.textContent)
      .toBe("weworkremotely");
    fireEvent.click(screen.getByRole("columnheader", { name: "Source" }));
    expect(titles()).toEqual(["Product Ops Lead", "Scrum Master", "Agile Coach"]);
  });

  it("a job found by several sources links each source to its own ad", () => {
    const links = [{ source: "arbeitnow", url: "https://arbeitnow/a1" }, { source: "ashby", url: "https://ashby/b7" }];
    render(<JobsTable jobs={[job({ id: 9, title: "Senior Revenue Ops", source: "arbeitnow, ashby", links })]}
      profile="SG_test" profiles={["SG_test"]} lang="en" withOld={false} withFar={false} />);
    const cell = screen.getByText("Senior Revenue Ops").closest("tr")!.querySelector('[data-label="Source"]')!;
    expect(cell.textContent).toBe("arbeitnow, ashby");
    expect([...cell.querySelectorAll("a")].map((a) => [a.textContent, a.getAttribute("href")])).toEqual(
      [["arbeitnow", "https://arbeitnow/a1"], ["ashby", "https://ashby/b7"]]);
  });

  it("a source link has the page's link color", () => {
    const style = document.createElement("style");
    style.textContent = readFileSync("app/jobs/jobs.css", "utf8");
    document.head.append(style);
    try {
      render(<JobsTable jobs={[job({ id: 9, title: "Senior Revenue Ops", source: "ashby", has_description: true,
        links: [{ source: "ashby", url: "https://ashby/b7" }] })]}
        profile="SG_test" profiles={["SG_test"]} lang="en" withOld={false} withFar={false} />);
      // jsdom ranks its default color of a link with an href above the page's `a` rule; a browser does not.
      const color = (element: Element) => {
        element.removeAttribute("href");
        return getComputedStyle(element).color;
      };
      const link = color(screen.getByRole("link", { name: "ashby" }));
      expect(link).toBe(color(screen.getByText("show description")));
      expect(link).not.toBe(color(screen.getByRole("link", { name: "Senior Revenue Ops" })));
    } finally {
      style.remove();
    }
  });

  it("filters by keyword in title, description and company, the description searched on the server", async () => {
    searchKeyword.mockImplementation(async (_profile: string, kw: string) =>
      ({ kanban: [2], GAMMA: [3] } as Record<string, number[]>)[kw] ?? []);
    show();
    set("Keyword", "kanban");
    await waitFor(() => expect(titles()).toEqual(["Scrum Master"]));
    expect(searchKeyword).toHaveBeenCalledWith("SG_test", "kanban");
    set("Keyword", "GAMMA");
    await waitFor(() => expect(titles()).toEqual(["Agile Coach"]));
    expect(count()).toBe("1 of 3 jobs");
  });

  it("filters by location and found dates", () => {
    show();
    set("Location", "barc");
    expect(titles()).toEqual(["Product Ops Lead"]);
    set("Location", "");
    set("Found from", "2026-11-20");
    expect(titles()).toEqual(["Scrum Master", "Product Ops Lead"]);
    set("Found from", "");
    set("Found to", "2026-11-26");
    expect(titles()).toEqual(["Product Ops Lead", "Agile Coach"]);
  });

  it("an unticked stage hides its jobs, several at once", () => {
    const jobs = ["Saved", "Applied", "Interview", "Offer", "Rejected"].map((stage, id) => job({ id, title: stage, stage }));
    render(<JobsTable jobs={jobs} profile="SG_test" profiles={["SG_test"]} lang="en" withOld={false} withFar={false} />);
    expect(box("Stage").textContent).toBe("All");
    fireEvent.click(box("Stage"));
    fireEvent.click(option("Stage", "Rejected"));
    expect(titles()).toEqual(["Saved", "Applied", "Interview", "Offer"]);
    expect(box("Stage").textContent).toBe("4 of 5");
    fireEvent.click(option("Stage", "Offer"));
    expect(titles()).toEqual(["Saved", "Applied", "Interview"]);
    fireEvent.click(option("Stage", "Rejected"));
    expect(titles()).toEqual(["Saved", "Applied", "Interview", "Rejected"]);
  });

  it("a job is listed while one of its work modes is ticked", () => {
    show();
    fireEvent.click(box("Work mode"));
    fireEvent.click(option("Work mode", "On-site (mentioned)"));
    expect(titles()).toEqual(["Product Ops Lead", "Agile Coach"]);
    fireEvent.click(option("Work mode", "Hybrid (mentioned)"));
    expect(titles()).toEqual(["Product Ops Lead", "Agile Coach"]);
    fireEvent.click(option("Work mode", "Remote"));
    expect(titles()).toEqual(["Agile Coach"]);
    fireEvent.click(option("Work mode", "Not stated (needs more info)"));
    expect(titles()).toEqual([]);
  });

  it("shows and filters Not clear, with the ad's words, apart from Not stated", () => {
    const jobs = [
      job({ id: 7, title: "Both", modes: ["unclear"], mode_words: "Trabajo remoto ... Empleo presencial" }),
      job({ id: 8, title: "Nothing" }),
    ];
    show("en", false, ["SG_test"], false, jobs);
    expect(screen.getByText("Not clear")).toBeTruthy();
    expect(screen.getByText("Trabajo remoto ... Empleo presencial")).toBeTruthy();
    fireEvent.click(box("Work mode"));
    fireEvent.click(option("Work mode", "Not clear (says both remote and on-site)"));
    expect(titles()).toEqual(["Nothing"]);
    cleanup();
    show("es", false, ["SG_test"], false, jobs);
    expect(screen.getByText("No está claro")).toBeTruthy();
    fireEvent.click(box("Modalidad"));
    fireEvent.click(option("Modalidad", "No está claro (dice remoto y presencial)"));
    expect(titles()).toEqual(["Nothing"]);
  });

  it("Clear filters ticks every stage and work mode again", () => {
    show();
    fireEvent.click(box("Work mode"));
    fireEvent.click(option("Work mode", "On-site (mentioned)"));
    fireEvent.click(box("Stage"));
    fireEvent.click(option("Stage", "Applied"));
    expect(titles()).toEqual(["Agile Coach"]);
    fireEvent.click(screen.getByRole("button", { name: "Clear filters" }));
    expect(titles()).toHaveLength(3);
    expect([box("Stage").textContent, box("Work mode").textContent]).toEqual(["All", "All"]);
    expect(option("Stage", "Applied").checked).toBe(true);
  });

  it("a filter's list closes on a click elsewhere and on Escape, not on a click in it", () => {
    show();
    fireEvent.click(box("Stage"));
    fireEvent.pointerDown(option("Stage", "Applied"));
    expect(screen.queryByRole("group", { name: "Stage" })).toBeTruthy();
    fireEvent.pointerDown(document.body);
    expect(screen.queryByRole("group", { name: "Stage" })).toBeNull();
    fireEvent.click(box("Stage"));
    fireEvent.keyDown(document.body, { key: "Escape" });
    expect(screen.queryByRole("group", { name: "Stage" })).toBeNull();
  });

  it("a job whose ad says nothing about its work mode shows Not stated", () => {
    show();
    expect(screen.getByText("Not stated")).toBeTruthy();
    cleanup();
    show("es");
    expect(screen.getByText("Sin indicar")).toBeTruthy();
  });

  it("clears the filters, and says when nothing matches", async () => {
    searchKeyword.mockResolvedValue([]);
    show();
    set("Keyword", "nothing like this");
    await waitFor(() => expect(titles()).toEqual([]));
    expect(screen.getByText("No jobs match these filters.")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Clear filters" }));
    expect(titles()).toHaveLength(3);
    expect((screen.getByLabelText("Keyword") as HTMLInputElement).value).toBe("");
  });

  it("shows the pay tag of a job with no yearly pay in Salary, its period in the page's language", () => {
    const shown = (tags: string[], fields: Partial<Job> = {}, lang: "en" | "es" = "en") => {
      cleanup();
      show(lang, false, ["SG_test"], false, [job({ id: 1, title: "A", tags, ...fields })]);
      return document.querySelector(`td[data-label="${lang === "es" ? "Salario" : "Salary"}"]`)!.textContent;
    };
    expect(shown(["2-5 yrs exp", "USD 15–18 per hour"])).toBe("USD 15–18 per hour");
    expect(shown(["USD 15–18 per hour"], {}, "es")).toBe("USD 15–18 por hora");
    expect(shown(["50000 - 55000 per month"])).toBe("50000 - 55000 per month");
    expect(shown(["145K - 217K per year"])).toBe("145K - 217K per year");
    expect(shown(["EUR 10.5 per hour"])).toBe("EUR 10.5 per hour");
    expect(shown(["EUR 5500"])).toBe("EUR 5500");
    expect(shown(["2-5 yrs exp", "ISO 9001", "TOP 100", "Flexible 0 - 40 hrs per week"])).toBe("");
    expect(shown(["USD 15–18 per hour"], { salary_min: 50000, salary_currency: "EUR" })).toBe("50,000 EUR");
  });

  it("sorts by a header, highest salary first, jobs with no value last either way", () => {
    show();
    fireEvent.click(screen.getByRole("columnheader", { name: /Salary/ }));
    expect(titles()).toEqual(["Product Ops Lead", "Agile Coach", "Scrum Master"]);
    fireEvent.click(screen.getByRole("columnheader", { name: /Salary/ }));
    expect(titles()).toEqual(["Agile Coach", "Product Ops Lead", "Scrum Master"]);
  });

  it("reads a description when it is first opened, in a row of its own under its job, removes it, and tags a republished job", async () => {
    openDescription.mockResolvedValue("Hybrid role in our office");
    show();
    expect(screen.queryByText("Hybrid role in our office")).toBeNull();
    fireEvent.click(screen.getAllByRole("button", { name: "show description" })[1]);
    const cell = (await screen.findByText("Hybrid role in our office")).closest("td")!;
    expect(openDescription).toHaveBeenCalledWith(1);
    expect(cell.colSpan).toBe(9);
    expect(cell.parentElement!.previousElementSibling).toBe(screen.getByRole("link", { name: "Product Ops Lead" }).closest("tr"));
    fireEvent.click(screen.getAllByRole("button", { name: "show description" })[1]);
    expect(screen.queryByText("Hybrid role in our office")).toBeNull();
    fireEvent.click(screen.getAllByRole("button", { name: "show description" })[1]);
    expect(await screen.findByText("Hybrid role in our office")).toBeTruthy();
    expect(openDescription).toHaveBeenCalledTimes(1);
    expect(screen.getAllByRole("button", { name: "show description" })).toHaveLength(2);
    expect(screen.getAllByText("Republished")).toHaveLength(1);
  });

  it("shows a description's Markdown formatted, its HTML as text, and a plain text's line breaks", async () => {
    openDescription.mockResolvedValue(
      "#### **¿Qué ofrecemos?:**\n\n**Contrato indefinido.**\n\n<script>alert(1)</script>\n\nLunes a viernes\nHorario de mañana");
    show();
    fireEvent.click(screen.getAllByRole("button", { name: "show description" })[1]);
    const heading = await screen.findByRole("heading", { level: 4 });
    expect(heading.textContent).toBe("¿Qué ofrecemos?:");
    expect(screen.getByText("Contrato indefinido.").tagName).toBe("STRONG");
    const desc = heading.closest(".desc-full")!;
    expect(desc.textContent).not.toMatch(/\*\*|####/);
    expect(desc.querySelector("script")).toBeNull();
    expect(desc.textContent).toContain("<script>alert(1)</script>");
    const lines = screen.getByText(/Lunes a viernes/);
    expect(lines.innerHTML).toBe("Lunes a viernes<br>\nHorario de mañana");
  });

  it("asks for the jobs not seen for 14 days, and for the recent ones again", () => {
    show();
    fireEvent.click(screen.getByLabelText("Show jobs not seen for 14 days"));
    expect(push).toHaveBeenCalledWith("/?old=1");
    cleanup();
    show("en", true);
    fireEvent.click(screen.getByLabelText("Show jobs not seen for 14 days"));
    expect(push).toHaveBeenCalledWith("/");
  });

  it("with several profiles, a picker lists them, the shown one selected, and asks for the one chosen", () => {
    show("en", false, ["SG", "SG_test", "colombiana"]);
    const picker = screen.getByLabelText("Profile") as HTMLSelectElement;
    expect([...picker.options].map((o) => o.value)).toEqual(["SG", "SG_test", "colombiana"]);
    expect(picker.value).toBe("SG_test");
    set("Profile", "colombiana");
    expect(push).toHaveBeenCalledWith("/?profile=colombiana");
  });

  it("with one profile, no picker", () => {
    show();
    expect(screen.queryByLabelText("Profile")).toBeNull();
  });

  it("the older-jobs toggle and the picker keep each other's choice", () => {
    show("en", false, ["SG", "SG_test"]);
    fireEvent.click(screen.getByLabelText("Show jobs not seen for 14 days"));
    expect(push).toHaveBeenCalledWith("/?profile=SG_test&old=1");
    cleanup();
    show("en", true, ["SG", "SG_test"]);
    set("Profile", "SG");
    expect(push).toHaveBeenCalledWith("/?profile=SG&old=1");
  });

  it("the tick box shows the jobs found too far with their reason", () => {
    const far = [
      job({ id: 7, title: "Associate Legal Zaragoza", location: "Barcelona",
        too_far: { town: "Zaragoza", km: 1255.4, words: "oficina de Zaragoza" } }),
      job({ id: 8, title: "Technical Manager", location: "Barcelona", too_far: { town: "Lyon", km: null, words: null } }),
    ];
    show();
    expect(screen.queryByText(/Too far/)).toBeNull();
    fireEvent.click(screen.getByLabelText("Show jobs found too far"));
    expect(push).toHaveBeenLastCalledWith("/?far=1");
    cleanup();
    show("en", true, ["SG", "SG_test"], true, far);
    expect(screen.getByText("Too far: Zaragoza, 1,255 km")).toBeTruthy();
    expect(screen.getByText("oficina de Zaragoza")).toBeTruthy();
    expect(screen.getByText("Too far: Lyon")).toBeTruthy();
    fireEvent.click(screen.getByLabelText("Show jobs found too far"));
    expect(push).toHaveBeenLastCalledWith("/?profile=SG_test&old=1");
    fireEvent.click(screen.getByLabelText("Show jobs not seen for 14 days"));
    expect(push).toHaveBeenLastCalledWith("/?profile=SG_test&far=1");
    set("Profile", "SG");
    expect(push).toHaveBeenLastCalledWith("/?profile=SG&old=1&far=1");
    cleanup();
    show("es", false, ["SG_test"], true, far);
    expect(screen.getByLabelText("Mostrar los empleos demasiado lejos")).toBeTruthy();
    expect(screen.getByText("Demasiado lejos: Lyon")).toBeTruthy();
  });

  it("each job's stage is a menu of the stages; the stage picked is sent for that job, then the page is read again", async () => {
    setJobStage.mockResolvedValue(undefined);
    show();
    const stage = screen.getByLabelText("Stage: Product Ops Lead") as HTMLSelectElement;
    expect([...stage.options].map((o) => o.value)).toEqual(["Saved", "Applied", "Interview", "Offer", "Rejected"]);
    expect(stage.value).toBe("Applied");
    fireEvent.change(stage, { target: { value: "Interview" } });
    expect(stage.value).toBe("Interview");
    expect(setJobStage).toHaveBeenCalledWith(1, "Interview");
    await waitFor(() => expect(refresh).toHaveBeenCalled());
  });

  it("a stage the server refuses goes back to the job's stage", async () => {
    setJobStage.mockRejectedValue(new Error("Profile SG_test: not allowed."));
    show();
    const stage = screen.getByLabelText("Stage: Product Ops Lead") as HTMLSelectElement;
    fireEvent.change(stage, { target: { value: "Offer" } });
    await waitFor(() => expect(stage.value).toBe("Applied"));
  });

  it("switches the theme", () => {
    show();
    const before = document.documentElement.getAttribute("data-theme");
    fireEvent.click(screen.getByRole("button", { name: /Dark|Light/ }));
    expect(document.documentElement.getAttribute("data-theme")).not.toBe(before);
  });

  it("the button starts a run of the shown profile, then shows it going", async () => {
    startRun.mockResolvedValue({ id: 42, going: true, ok: false, since: "2026-12-03T13:05:00Z" });
    show();
    fireEvent.click(await screen.findByRole("button", { name: "Start a run" }));
    expect(startRun).toHaveBeenCalledWith("SG_test");
    expect(await screen.findByText(/^Run going since/)).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Start a run" })).toBeNull();
  });

  it("a start refused shows why, and the button stays", async () => {
    startRun.mockResolvedValueOnce("going").mockRejectedValueOnce(new Error("GitHub answered 401"));
    show();
    fireEvent.click(await screen.findByRole("button", { name: "Start a run" }));
    expect(await screen.findByText("A run for this profile is already going")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Start a run" }));
    expect(await screen.findByText("The run could not start")).toBeTruthy();
  });

  it("a going run is asked again every 30 s; when it ends, the page says so and reads the jobs again", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    try {
      for (const [ok, text] of [[true, "Run finished"], [false, "Run failed"]] as const) {
        runOf.mockResolvedValueOnce({ id: 5, going: true, ok: false, since: "2026-12-03T13:05:00Z" })
          .mockResolvedValueOnce({ id: 5, going: false, ok, since: "2026-12-03T13:05:00Z" });
        show();
        expect(await screen.findByText(/^Run going since/)).toBeTruthy();
        expect(runOf).toHaveBeenLastCalledWith("SG_test");
        await vi.advanceTimersByTimeAsync(30_000);
        expect(await screen.findByText(text)).toBeTruthy();
        expect(runOf).toHaveBeenLastCalledWith("SG_test", 5);
        expect(refresh).toHaveBeenCalled();
        expect(screen.getByRole("button", { name: "Start a run" })).toBeTruthy();
        cleanup();
        vi.clearAllMocks();
      }
    } finally {
      vi.useRealTimers();
    }
  });

  it("shows the page texts in Spanish", () => {
    show("es");
    expect(screen.getByRole("columnheader", { name: /Título/ })).toBeTruthy();
    expect(screen.getByRole("columnheader", { name: /Visto por última vez/ })).toBeTruthy();
    expect(screen.getByLabelText("Palabra clave")).toBeTruthy();
    expect(box("Etapa").textContent).toBe("Todas");
    fireEvent.click(box("Etapa"));
    fireEvent.click(option("Etapa", "Rechazado"));
    expect(box("Etapa").textContent).toBe("4 de 5");
    expect(screen.getByRole("button", { name: "Iniciar una búsqueda" })).toBeTruthy();
    expect(count()).toBe("3 de 3 empleos");
    const stage = screen.getByLabelText("Etapa: Product Ops Lead") as HTMLSelectElement;
    expect(stage.selectedOptions[0].textContent).toBe("Postulado");
    cleanup();
    show("es", false, ["SG", "SG_test"]);
    expect(screen.getByLabelText("Perfil")).toBeTruthy();
  });
});
