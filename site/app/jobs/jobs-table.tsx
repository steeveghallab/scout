"use client";
// The jobs page: filters, sort, descriptions, theme and page texts, plus each job's
// last-seen date, the toggles for the jobs not seen for OLD_AFTER_DAYS and for those found too far (lib/jobs.ts) and, when the login sees several
// profiles (the admin), a profile picker; under the title, the shown profile's search, a form saved on the server, then the page is read again. A description is read when it is first opened; a keyword is searched in the
// descriptions on the server; a stage picked is saved on the server, then the page is read again. A button starts
// a run of the shown profile on GitHub; a going run is asked again every RUN_CHECK_MS, and its end reads the page again.
import { useRouter } from "next/navigation";
import { Fragment, useEffect, useRef, useState } from "react";
import Markdown from "react-markdown";
import remarkBreaks from "remark-breaks";
import type { Job, TooFar } from "../../lib/jobs";
import { pageAddress } from "../../lib/page-address";
import type { ProfileSearch, ViewerLanguage } from "../../lib/profiles";
import { hasCity } from "../../lib/search-cities";
import { SEARCH_LANGUAGES } from "../../lib/search-languages";
import { SignOut } from "../sign-out";
import { STAGES } from "../../lib/stages";
import type { PlaceCheck } from "../../lib/towns";
import type { Run } from "../../lib/github";
import { checkPlace, openDescription, runOf, saveSearch, searchKeyword, setJobStage, startRun } from "./actions";
import { translate } from "./texts";
import "./jobs.css";

const LOCALE: Record<ViewerLanguage, string> = { en: "en-US", es: "es-ES" };
const DESC_FIRST = new Set(["date_found", "date_posted", "salary_min", "last_seen_at"]);
const COLUMNS: [keyof Job, string][] = [
  ["title", "Title"], ["company_name", "Company"], ["source", "Source"],
  ["location", "Location"], ["salary_min", "Salary"],
  ["stage", "Stage"], ["date_posted", "Published"], ["date_found", "Found"], ["last_seen_at", "Last seen"],
];
// A work mode of a job and its name in the filter.
const WORK_MODES: [string, string][] = [
  ["remote", "Remote"], ["hybrid", "Hybrid (mentioned)"], ["onsite", "On-site (mentioned)"],
  ["unclear", "Not clear (says both remote and on-site)"], ["unknown", "Not stated (needs more info)"],
];
const NO_TEXT_FILTERS = { keyword: "", location: "", dateFrom: "", dateTo: "" };
/** `stagesOff` and `modesOff`: the values unticked. */
const NO_FILTERS = { ...NO_TEXT_FILTERS, stagesOff: [] as string[], modesOff: [] as string[] };
const RUN_CHECK_MS = 30_000;
/** The tag of a pay that is not yearly or names no currency: "USD 15–18 per hour", "50000 - 55000 per month", "EUR 5500". */
const AMOUNTS = String.raw`\d[\d.,]*(?:e\+\d+)?[kKmM]?(?:\s*[-–]\s*\d[\d.,]*(?:e\+\d+)?[kKmM]?)?`;
const PAY_TAG = new RegExp(
  `^(?:(?:[A-Z]{3} )?${AMOUNTS} (per (?:hour|day|week|month|year))|(?:USD|EUR|GBP|CHF|CAD|BRL|INR|JPY) ${AMOUNTS})$`, "i");

/** `search`: the server's search of `f.keyword` (lib/jobs.ts searchJobs); until it answers, title and company. */
function matches(job: Job, f: typeof NO_FILTERS, search: { keyword: string; ids: Set<number> }): boolean {
  const kw = f.keyword.trim().toLowerCase();
  if (kw) {
    const hit = search.keyword === f.keyword ? search.ids.has(job.id)
      : `${job.title ?? ""} ${job.company_name ?? ""}`.toLowerCase().includes(kw);
    if (!hit) return false;
  }
  const loc = f.location.trim().toLowerCase();
  if (loc && !(job.location ?? "").toLowerCase().includes(loc)) return false;
  if (job.modes.every((mode) => f.modesOff.includes(mode))) return false;
  if (f.stagesOff.includes(job.stage)) return false;
  const found = job.date_found ?? "";
  if (f.dateFrom && found < f.dateFrom) return false;
  if (f.dateTo && found > f.dateTo) return false;
  return true;
}

function sortJobs(jobs: Job[], key: keyof Job, dir: number): Job[] {
  return [...jobs].sort((a, b) => {
    const av = a[key] ?? "", bv = b[key] ?? "";
    // Jobs without a value (no publication date, no salary…) go last, whichever the direction
    if ((av === "") !== (bv === "")) return av === "" ? 1 : -1;
    if (av < bv) return -dir;
    if (av > bv) return dir;
    const ad = a.date_found ?? "", bd = b.date_found ?? "";
    return ad < bd ? 1 : ad > bd ? -1 : 0;
  });
}

/** A filter: a closed box that says how many of `options` (value, name) are ticked; a click opens their tick boxes, a
 * click elsewhere or Escape closes them. `off`: the values unticked. */
function TickFilter({ name, options, off, onChange, t }: {
  name: string; options: [string, string][]; off: string[]; onChange: (off: string[]) => void; t: (key: string) => string;
}) {
  const [open, setOpen] = useState(false);
  const root = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!open) return;
    const press = (e: PointerEvent) => { if (!root.current?.contains(e.target as Node)) setOpen(false); };
    const key = (e: KeyboardEvent) => { if (e.key === "Escape") setOpen(false); };
    document.addEventListener("pointerdown", press);
    document.addEventListener("keydown", key);
    return () => {
      document.removeEventListener("pointerdown", press);
      document.removeEventListener("keydown", key);
    };
  }, [open]);
  const ticked = off.length ? `${options.length - off.length} ${t("of")} ${options.length}` : t("All");
  return (
    <div className="field tick-filter" ref={root}>
      <span className="field-name">{name}</span>
      <button type="button" aria-label={`${name}: ${ticked}`} aria-expanded={open} onClick={() => setOpen(!open)}>{ticked}</button>
      {open && (
        <div className="tick-list" role="group" aria-label={name}>
          {options.map(([value, label]) => (
            <label key={value}>
              <input type="checkbox" checked={!off.includes(value)}
                onChange={() => onChange(off.includes(value) ? off.filter((v) => v !== value) : [...off, value])} />
              {label}
            </label>
          ))}
        </div>
      )}
    </div>
  );
}

/** A list of lines, one per line with its remove button (off for the last one when `keepOne`) and `markLabel` after each
 * line of `marked`, and a box to add one. With `check`, a line is added when the town list names it once; else the
 * texts it offers are listed, a click adds one; a line it does not hold is added as typed by a click on `t("Add anyway")`. */
function Lines({ name, values, onChange, keepOne, addLabel, removeLabel, newLabel, marked = [], markLabel = "", check, t }: {
  name: string; values: string[]; onChange: (values: string[]) => void; keepOne: boolean; addLabel: string;
  removeLabel: string; newLabel: string; marked?: string[]; markLabel?: string;
  check?: (value: string) => Promise<PlaceCheck>; t?: (key: string) => string;
}) {
  const [line, setLine] = useState("");
  const [offer, setOffer] = useState<{ value: string; several: boolean; choices: string[] } | null>(null);
  const keep = (value: string) => {
    if (value && !values.includes(value)) onChange([...values, value]);
    setLine("");
    setOffer(null);
  };
  const add = async () => {
    const value = line.trim();
    setOffer(null);
    if (!value || !check) return keep(value);
    let checked: PlaceCheck;
    try {
      checked = await check(value);
    } catch {
      return keep(value); // the town list could not answer: the next run checks the place
    }
    if (checked.found) keep(value);
    else setOffer({ value, several: checked.several, choices: checked.choices });
  };
  return (
    <div className="search-lines">
      <strong>{name}:</strong>
      <ul aria-label={name}>
        {values.map((value) => (
          <li key={value}>
            <span>{value}</span>
            {marked.includes(value) && <em className="not-found">{markLabel}</em>}
            <button type="button" aria-label={`${removeLabel} ${value}`} disabled={keepOne && values.length === 1}
              onClick={() => onChange(values.filter((v) => v !== value))}>×</button>
          </li>
        ))}
      </ul>
      <input type="text" aria-label={newLabel} value={line} onChange={(e) => setLine(e.target.value)}
        onKeyDown={(e) => { if (e.key === "Enter") { e.preventDefault(); add(); } }} />
      <button type="button" aria-label={addLabel} onClick={add}>{addLabel}</button>
      {offer && t && (
        <div className="place-offer" role="group" aria-label={offer.value}>
          <span>{offer.value}: {t(offer.several ? "names several places, pick one:"
            : offer.choices.length ? "is not a known place. Did you mean:" : "is not in the town list (over 1,000 people).")}</span>
          {offer.choices.map((choice) => <button type="button" key={choice} onClick={() => keep(choice)}>{choice}</button>)}
          {!offer.several && <button type="button" onClick={() => keep(offer.value)}>{t("Add anyway")}</button>}
        </div>
      )}
    </div>
  );
}

/** The search of `profile`: jobs and places one per line, each place the last run did not find marked, Remote, km and
 * languages; nothing is kept until it is saved, and a search with no city is not saved. */
function SearchForm({ profile, saved, lang }: { profile: string; saved: ProfileSearch; lang: ViewerLanguage }) {
  const router = useRouter();
  const t = (key: string) => translate(lang, key);
  const [search, setSearch] = useState(saved);
  const [km, setKm] = useState(saved.nearbyKm === null ? "" : String(saved.nearbyKm));
  const [note, setNote] = useState("");
  const remote = search.locations.includes("Remote");
  const places = search.locations.filter((place) => place !== "Remote");
  const languageName = new Intl.DisplayNames([LOCALE[lang]], { type: "language" });

  async function save() {
    setNote("");
    if (!hasCity(search.locations)) {
      setNote(t("Add at least one city"));
      return;
    }
    try {
      const { keywords, locations, languages } = search;
      await saveSearch(profile, { keywords, locations, nearbyKm: km.trim() === "" ? null : Number(km), languages });
      setNote(t("Search saved"));
      router.refresh();
    } catch {
      setNote(t("The search could not be saved"));
    }
  }

  return (
    <div className="profile-search" data-testid="search">
      <Lines name={t("Jobs searched")} values={search.keywords} keepOne addLabel={t("Add job")}
        removeLabel={t("Remove")} newLabel={t("New job")}
        onChange={(keywords) => setSearch((s) => ({ ...s, keywords }))} />
      <Lines name={t("Where")} values={places} keepOne addLabel={t("Add place")}
        removeLabel={t("Remove")} newLabel={t("New place")} marked={saved.notFound}
        markLabel={t("not found: write it as City, Country")} check={(place) => checkPlace(place, lang)} t={t}
        onChange={(list) => setSearch((s) => ({ ...s, locations: remote ? [...list, "Remote"] : list }))} />
      <div className="search-options">
        <label>
          <input type="checkbox" checked={remote} onChange={() => setSearch((s) => ({
            ...s, locations: remote ? s.locations.filter((p) => p !== "Remote") : [...s.locations, "Remote"],
          }))} />
          {t("Remote")}
        </label>
        <label htmlFor="nearbyKm">{t("km around the places")}</label>
        <input id="nearbyKm" type="number" min={1} step={1} value={km} onChange={(e) => setKm(e.target.value)} />
      </div>
      <fieldset className="search-options">
        <legend>{t("Languages")}:</legend>
        {SEARCH_LANGUAGES.map((code) => {
          const on = search.languages.includes(code);
          return (
            <label key={code}>
              <input type="checkbox" checked={on} disabled={on && search.languages.length === 1}
                onChange={() => setSearch((s) => ({
                  ...s, languages: on ? s.languages.filter((c) => c !== code) : [...s.languages, code],
                }))} />
              {languageName.of(code) ?? code}
            </label>
          );
        })}
      </fieldset>
      <div className="search-options">
        <button type="button" onClick={save}>{t("Save the search")}</button>
        {note && <span className="run-status">{note}</span>}
      </div>
    </div>
  );
}

export function JobsTable({ jobs, profile, profiles, lang, withOld, withFar, profileSearch }: {
  jobs: Job[]; profile: string; profiles: string[]; lang: ViewerLanguage; withOld: boolean; withFar: boolean;
  profileSearch?: ProfileSearch;
}) {
  const router = useRouter();
  const t = (key: string) => translate(lang, key);
  const number = (n: number) => n.toLocaleString(LOCALE[lang]);
  const [filters, setFilters] = useState(NO_FILTERS);
  const [sort, setSort] = useState<{ key: keyof Job; dir: number }>({ key: "date_found", dir: -1 });
  const [open, setOpen] = useState<Set<number>>(new Set());
  const [texts, setTexts] = useState<Map<number, string>>(new Map());
  const [search, setSearch] = useState({ keyword: "", ids: new Set<number>() });
  const [theme, setTheme] = useState<"light" | "dark">("light");
  // The stages picked, shown until the server's jobs hold them; a stage refused goes back to the job's.
  const [picked, setPicked] = useState<Map<number, string>>(new Map());
  // The shown profile's newest run on GitHub, and what the page says about the last start or end.
  const [run, setRun] = useState<Run | null>(null);
  const [runNote, setRunNote] = useState("");

  // Theme: the OS preference by default, an explicit choice remembered per browser.
  useEffect(() => {
    document.documentElement.lang = lang;
    let saved: string | null = null;
    try { saved = localStorage.getItem("scout-viewer-theme"); } catch { /* private mode */ }
    const systemDark = window.matchMedia?.("(prefers-color-scheme: dark)").matches;
    const initial = saved === "dark" || saved === "light" ? saved : systemDark ? "dark" : "light";
    document.documentElement.setAttribute("data-theme", initial);
    setTheme(initial);
  }, [lang]);

  function switchTheme() {
    const next = theme === "dark" ? "light" : "dark";
    document.documentElement.setAttribute("data-theme", next);
    setTheme(next);
    try { localStorage.setItem("scout-viewer-theme", next); } catch { /* ignore */ }
  }

  // The keyword is searched on the server once typing pauses.
  useEffect(() => {
    const keyword = filters.keyword;
    if (!keyword.trim()) return;
    const timer = setTimeout(async () => {
      const ids = await searchKeyword(profile, keyword);
      setSearch({ keyword, ids: new Set(ids) });
    }, 300);
    return () => clearTimeout(timer);
  }, [filters.keyword, profile]);

  useEffect(() => {
    let live = true;
    setRun(null);
    setRunNote("");
    runOf(profile).then((r) => { if (live) setRun(r); }, () => { /* status unknown: the button stays */ });
    return () => { live = false; };
  }, [profile]);

  useEffect(() => {
    if (!run?.going) return;
    const timer = setTimeout(async () => {
      try {
        const now = await runOf(profile, run.id);
        if (now && !now.going) {
          setRunNote(t(now.ok ? "Run finished" : "Run failed"));
          router.refresh();
        }
        setRun(now);
      } catch {
        setRun({ ...run }); // asked again at the next check
      }
    }, RUN_CHECK_MS);
    return () => clearTimeout(timer);
  }, [run, profile]);

  async function start() {
    setRunNote("");
    try {
      const started = await startRun(profile);
      if (started === "going") setRunNote(t("A run for this profile is already going"));
      else setRun(started);
    } catch {
      setRunNote(t("The run could not start"));
    }
  }

  function sortBy(key: keyof Job) {
    setSort((s) => (s.key === key ? { key, dir: -s.dir } : { key, dir: DESC_FIRST.has(key) ? -1 : 1 }));
  }

  async function toggleDescription(id: number) {
    if (!texts.has(id)) {
      const text = await openDescription(id);
      setTexts((m) => new Map(m).set(id, text));
    }
    setOpen((o) => {
      const next = new Set(o);
      if (!next.delete(id)) next.add(id);
      return next;
    });
  }

  async function pickStage(id: number, stage: string) {
    setPicked((m) => new Map(m).set(id, stage));
    try {
      await setJobStage(id, stage);
      router.refresh();
    } catch {
      setPicked((m) => {
        const next = new Map(m);
        next.delete(id);
        return next;
      });
    }
  }

  const field = (name: keyof typeof NO_TEXT_FILTERS) => ({
    id: name,
    value: filters[name],
    onChange: (e: { target: { value: string } }) => setFilters((f) => ({ ...f, [name]: e.target.value })),
  });

  function salary(job: Job): string {
    if (!job.salary_min && !job.salary_max) {
      const pay = job.tags.map((tag) => PAY_TAG.exec(tag)).find(Boolean);
      return pay ? (pay[1] ? pay[0].replace(pay[1], t(pay[1].toLowerCase())) : pay[0]) : "";
    }
    const cur = job.salary_currency ?? "";
    if (job.salary_min && job.salary_max && job.salary_min !== job.salary_max) {
      return `${number(job.salary_min)}–${number(job.salary_max)} ${cur}`.trim();
    }
    return `${number((job.salary_min || job.salary_max)!)} ${cur}`.trim();
  }

  const modeLabel: Record<string, string> = {
    remote: t("Remote"), hybrid: t("Hybrid"), onsite: t("On-site"), unclear: t("Not clear"), unknown: t("Not stated"),
  };
  // The page's address: the profile only when there is a picker.
  function pageFor(shownProfile: string, old: boolean, far: boolean): string {
    return pageAddress(profiles.length > 1 ? shownProfile : null, old, far);
  }

  function tooFar({ town, km }: TooFar): string {
    const where = [town, km === null ? null : `${number(Math.round(km))} km`].filter(Boolean).join(", ");
    return where ? `${t("Too far")}: ${where}` : t("Too far");
  }

  const shown = sortJobs(jobs.filter((j) => matches(j, filters, search)), sort.key, sort.dir);

  return (
    <main className="jobs-page">
      <div className="header-row">
        <h1>Scout — {t("Jobs of")} {profile}</h1>
        <div className="header-actions">
          {profiles.length > 1 && (
            <>
              <label htmlFor="profile">{t("Profile")}</label>
              <select id="profile" value={profile} onChange={(e) => router.push(pageFor(e.target.value, withOld, withFar))}>
                {profiles.map((p) => <option key={p} value={p}>{p}</option>)}
              </select>
            </>
          )}
          {run?.going ? (
            <span className="run-status">
              {t("Run going since")} {new Date(run.since).toLocaleTimeString(LOCALE[lang], { hour: "2-digit", minute: "2-digit" })}
            </span>
          ) : (
            <>
              {runNote && <span className="run-status">{runNote}</span>}
              <button onClick={start}>{t("Start a run")}</button>
            </>
          )}
          <button onClick={switchTheme}>
            {theme === "dark" ? `☀️ ${t("Light")}` : `🌙 ${t("Dark")}`}
          </button>
          <SignOut label={t("Sign out")} />
        </div>
      </div>

      {profileSearch && <SearchForm key={profile} profile={profile} saved={profileSearch} lang={lang} />}

      <div className="filters">
        <div className="field">
          <label htmlFor="keyword">{t("Keyword")}</label>
          <input type="text" placeholder={t("title, description, company…")} {...field("keyword")} />
        </div>
        <div className="field">
          <label htmlFor="location">{t("Location")}</label>
          <input type="text" placeholder={t("e.g. Barcelona")} {...field("location")} />
        </div>
        <div className="field">
          <label htmlFor="dateFrom">{t("Found from")}</label>
          <input type="date" {...field("dateFrom")} />
        </div>
        <div className="field">
          <label htmlFor="dateTo">{t("Found to")}</label>
          <input type="date" {...field("dateTo")} />
        </div>
        {/* values stay the English stage names stored in the database */}
        <TickFilter name={t("Stage")} options={STAGES.map((s) => [s, t(s)])} off={filters.stagesOff} t={t}
          onChange={(stagesOff) => setFilters((f) => ({ ...f, stagesOff }))} />
        <TickFilter name={t("Work mode")} options={WORK_MODES.map(([mode, label]) => [mode, t(label)])} off={filters.modesOff} t={t}
          onChange={(modesOff) => setFilters((f) => ({ ...f, modesOff }))} />
        <button className="clear-btn" onClick={() => setFilters(NO_FILTERS)}>{t("Clear filters")}</button>
        <label className="old-toggle">
          <input type="checkbox" checked={withOld} onChange={() => router.push(pageFor(profile, !withOld, withFar))} />
          {t("Show jobs not seen for 14 days")}
        </label>
        <label className="old-toggle">
          <input type="checkbox" checked={withFar} onChange={() => router.push(pageFor(profile, withOld, !withFar))} />
          {t("Show jobs found too far")}
        </label>
      </div>

      <div className="count" data-testid="count">
        {number(shown.length)} {t("of")} {number(jobs.length)} {t("jobs")}
      </div>

      {shown.length === 0 ? (
        <div className="no-results">{t("No jobs match these filters.")}</div>
      ) : (
        <table>
          <thead>
            <tr>
              {COLUMNS.map(([key, label]) => (
                <th key={key} className={key === sort.key ? "sorted" : undefined} onClick={() => sortBy(key)}>
                  {t(label)}{key === sort.key ? (sort.dir === -1 ? " ▼" : " ▲") : ""}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {shown.map((job) => (
              <Fragment key={job.id}>
              <tr className={open.has(job.id) ? "desc-open" : undefined}>
                <td data-label={t("Title")}>
                  <div className="job-title">
                    <a href={job.url ?? undefined} target="_blank" rel="noopener">{job.title}</a>
                  </div>
                  {job.has_description && (
                    <button className="desc-toggle" onClick={() => toggleDescription(job.id)}>
                      {t("show description")}
                    </button>
                  )}
                </td>
                <td data-label={t("Company")} className="company">{job.company_name}</td>
                <td data-label={t("Source")}>
                  {job.links.length ? job.links.map((link, i) => (
                    <Fragment key={link.url}>
                      {i ? ", " : ""}<a href={link.url} target="_blank" rel="noopener">{link.source}</a>
                    </Fragment>
                  )) : job.source}
                </td>
                <td data-label={t("Location")}>
                  {job.location}{" "}
                  {job.modes.map((m) => (
                    <span key={m} className={`remote-tag${m === "unknown" || m === "unclear" ? " mode-unknown" : ""}`}>{modeLabel[m]}</span>
                  ))}
                  {job.mode_words && <q className="mode-words">{job.mode_words}</q>}
                  {job.too_far && (
                    <div className="too-far">
                      <strong>{tooFar(job.too_far)}</strong>
                      {job.too_far.words && <q>{job.too_far.words}</q>}
                    </div>
                  )}
                </td>
                <td data-label={t("Salary")}>{salary(job)}</td>
                <td data-label={t("Stage")}>
                  <select
                    aria-label={`${t("Stage")}: ${job.title}`}
                    className={`stage-badge stage-${picked.get(job.id) ?? job.stage}`}
                    value={picked.get(job.id) ?? job.stage}
                    onChange={(e) => pickStage(job.id, e.target.value)}
                  >
                    {STAGES.map((s) => <option key={s} value={s}>{t(s)}</option>)}
                  </select>
                </td>
                <td data-label={t("Published")} className="published">
                  {(job.date_posted ?? "").slice(0, 10)}
                  {job.tags.includes("republished") && (
                    <> <span className="repub-tag" title={t("Published again: the latest publication date is shown")}>
                      {t("Republished")}
                    </span></>
                  )}
                </td>
                <td data-label={t("Found")}>{job.date_found}</td>
                <td data-label={t("Last seen")}>{job.last_seen_at.slice(0, 10)}</td>
              </tr>
              {open.has(job.id) && (
                <tr className="desc-row">
                  {/* Markdown; its HTML is shown as text, a line break is kept */}
                  <td colSpan={COLUMNS.length}><div className="desc-full">
                    <Markdown remarkPlugins={[remarkBreaks]}>{texts.get(job.id)}</Markdown>
                  </div></td>
                </tr>
              )}
              </Fragment>
            ))}
          </tbody>
        </table>
      )}
    </main>
  );
}
