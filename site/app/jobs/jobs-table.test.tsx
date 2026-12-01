import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { Job } from "../../lib/jobs";

const { push } = vi.hoisted(() => ({ push: vi.fn() }));
vi.mock("next/navigation", () => ({ useRouter: () => ({ push, refresh: vi.fn() }) }));
vi.mock("../../lib/auth-client", () => ({ authClient: { signOut: vi.fn() } }));

import { JobsTable } from "./jobs-table";

afterEach(() => {
  cleanup();
  vi.clearAllMocks();
});

function job(fields: Partial<Job>): Job {
  return {
    id: 0, title: null, company_name: null, company_domain: null, url: "https://jobs.test/x", location: null,
    remote: false, salary_min: null, salary_max: null, salary_currency: null, posting_language: null,
    date_posted: null, date_found: null, tags: [], description: null, apply_url: null, profile: "SG_test",
    stage: "Saved", notes: null, last_seen_at: "2026-11-30T06:00:00.000000+00:00", ...fields,
  };
}

const JOBS = [
  job({
    id: 1, title: "Product Ops Lead", company_name: "Acme", location: "Barcelona, Spain", remote: true,
    salary_min: 50000, salary_max: 60000, salary_currency: "EUR", stage: "Applied",
    date_posted: "2026-11-20T00:00:00", date_found: "2026-11-25", tags: ["republished"],
    description: "Hybrid role in our office", last_seen_at: "2026-11-29T06:00:00.000000+00:00",
  }),
  job({
    id: 2, title: "Scrum Master", company_name: "Beta", location: "Madrid", date_found: "2026-11-28",
    description: "On-site work with kanban",
  }),
  job({ id: 3, title: "Agile Coach", company_name: "Gamma", location: "Remote", salary_min: 40000, date_found: "2026-11-10" }),
];

function show(lang: "en" | "es" = "en", withOld = false) {
  render(<JobsTable jobs={JOBS} profile="SG_test" lang={lang} withOld={withOld} />);
}

const titles = () => screen.queryAllByRole("link").map((a) => a.textContent);
const count = () => screen.getByTestId("count").textContent;
const set = (label: string, value: string) => fireEvent.change(screen.getByLabelText(label), { target: { value } });

describe("jobs table", () => {
  it("shows the viewer's columns, the last-seen date, newest found first, and the count", () => {
    show();
    expect(screen.getAllByRole("columnheader").map((th) => th.textContent?.replace(/ [▲▼]$/, ""))).toEqual(
      ["Title", "Company", "Location", "Salary", "Stage", "Published", "Found", "Last seen"],
    );
    expect(titles()).toEqual(["Scrum Master", "Product Ops Lead", "Agile Coach"]);
    expect(count()).toBe("3 of 3 jobs");
    const first = screen.getAllByRole("row")[2];
    expect(first.textContent).toContain("50,000–60,000 EUR");
    expect(first.textContent).toContain("2026-11-20");
    expect(first.textContent).toContain("2026-11-29");
  });

  it("filters by keyword in title, description and company", () => {
    show();
    set("Keyword", "kanban");
    expect(titles()).toEqual(["Scrum Master"]);
    set("Keyword", "GAMMA");
    expect(titles()).toEqual(["Agile Coach"]);
    expect(count()).toBe("1 of 3 jobs");
  });

  it("filters by location, found dates and stage", () => {
    show();
    set("Location", "barc");
    expect(titles()).toEqual(["Product Ops Lead"]);
    set("Location", "");
    set("Found from", "2026-11-20");
    expect(titles()).toEqual(["Scrum Master", "Product Ops Lead"]);
    set("Found from", "");
    set("Found to", "2026-11-26");
    expect(titles()).toEqual(["Product Ops Lead", "Agile Coach"]);
    set("Found to", "");
    set("Stage", "Applied");
    expect(titles()).toEqual(["Product Ops Lead"]);
  });

  it("filters by work mode, worked out from the remote flag and the text", () => {
    show();
    set("Work mode", "remote");
    expect(titles()).toEqual(["Product Ops Lead"]);
    set("Work mode", "hybrid");
    expect(titles()).toEqual(["Product Ops Lead"]);
    set("Work mode", "onsite");
    expect(titles()).toEqual(["Scrum Master"]);
    set("Work mode", "unknown");
    expect(titles()).toEqual(["Agile Coach"]);
  });

  it("clears the filters, and says when nothing matches", () => {
    show();
    set("Keyword", "nothing like this");
    expect(titles()).toEqual([]);
    expect(screen.getByText("No jobs match these filters.")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Clear filters" }));
    expect(titles()).toHaveLength(3);
    expect((screen.getByLabelText("Keyword") as HTMLInputElement).value).toBe("");
  });

  it("sorts by a header, highest salary first, jobs with no value last either way", () => {
    show();
    fireEvent.click(screen.getByRole("columnheader", { name: /Salary/ }));
    expect(titles()).toEqual(["Product Ops Lead", "Agile Coach", "Scrum Master"]);
    fireEvent.click(screen.getByRole("columnheader", { name: /Salary/ }));
    expect(titles()).toEqual(["Agile Coach", "Product Ops Lead", "Scrum Master"]);
  });

  it("shows and hides a description, and tags a republished job", () => {
    show();
    const text = screen.getByText("Hybrid role in our office");
    expect(text.hidden).toBe(true);
    fireEvent.click(screen.getAllByRole("button", { name: "show description" })[1]);
    expect(text.hidden).toBe(false);
    fireEvent.click(screen.getAllByRole("button", { name: "show description" })[1]);
    expect(text.hidden).toBe(true);
    expect(screen.getAllByRole("button", { name: "show description" })).toHaveLength(2);
    expect(screen.getAllByText("Republished")).toHaveLength(1);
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

  it("switches the theme", () => {
    show();
    const before = document.documentElement.getAttribute("data-theme");
    fireEvent.click(screen.getByRole("button", { name: /Dark|Light/ }));
    expect(document.documentElement.getAttribute("data-theme")).not.toBe(before);
  });

  it("shows the page texts in Spanish", () => {
    show("es");
    expect(screen.getByRole("columnheader", { name: /Título/ })).toBeTruthy();
    expect(screen.getByRole("columnheader", { name: /Visto por última vez/ })).toBeTruthy();
    expect(screen.getByLabelText("Palabra clave")).toBeTruthy();
    expect(count()).toBe("3 de 3 empleos");
    expect(screen.getByText("Postulado", { selector: "span" })).toBeTruthy();
  });
});
