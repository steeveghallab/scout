#!/usr/bin/env python3
"""
scripts/check_sources.py — source feasibility prober

Usage:
  python scripts/check_sources.py                    # probe all unchecked sources
  python scripts/check_sources.py --recheck          # re-probe all sources
  python scripts/check_sources.py --recheck <name>   # re-probe one source
  python scripts/check_sources.py --ats <company> [--guess greenhouse lever ashby]

Dependencies: requests, PyYAML (+ stdlib). Never imported by src/.
"""

import argparse
import csv
import sys
import time
import urllib.parse
import urllib.robotparser
import warnings
from datetime import datetime, timezone
from pathlib import Path

import requests

warnings.filterwarnings("ignore", message="Unverified HTTPS request")

# ── paths ─────────────────────────────────────────────────────────────────────
ROOT            = Path(__file__).parent.parent
SOURCES_CSV     = ROOT / "docs/source-research/sources.csv"
FEASIBILITY_CSV = ROOT / "docs/source-research/feasibility.csv"
LOG_PROBE_MD    = ROOT / "docs/source-research/_log_probe.md"
FEASIBILITY_MD  = ROOT / "docs/source-research/feasibility.md"

# ── constants ─────────────────────────────────────────────────────────────────
USER_AGENT  = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/124.0.0.0 Safari/537.36"
)
TIMEOUT     = 15
DELAY       = 1.5          # seconds between requests
RANGE_HDR   = "bytes=0-4095"

FEASIBILITY_COLS = [
    "name", "kind", "region", "url", "ease_hint", "tos_flag",
    "robots_position", "probe_method", "http_status", "content_type",
    "ease_actual", "block_marker", "notes_probe", "timestamp",
]

ATS_PATTERNS = {
    "greenhouse":      "https://boards-api.greenhouse.io/v1/boards/{t}/jobs",
    "lever":           "https://api.lever.co/v0/postings/{t}?mode=json",
    "ashby":           "https://api.ashbyhq.com/posting-api/job-board/{t}",
    "recruitee":       "https://{t}.recruitee.com/api/offers/",
    "personio":        "https://{t}.jobs.personio.de/xml",
    "workable":        "https://apply.workable.com/api/v1/widget/accounts/{t}",
    "smartrecruiters": "https://api.smartrecruiters.com/v1/companies/{t}/postings",
    "teamtailor":      "https://{t}.teamtailor.com/jobs.rss",
}


# ── HTTP session ──────────────────────────────────────────────────────────────

def make_session() -> requests.Session:
    s = requests.Session()
    s.headers.update({"User-Agent": USER_AGENT})
    return s


# ── robots.txt ────────────────────────────────────────────────────────────────

def check_robots(sess: requests.Session, url: str) -> str:
    parsed     = urllib.parse.urlparse(url)
    robots_url = f"{parsed.scheme}://{parsed.netloc}/robots.txt"
    try:
        r = sess.get(robots_url, timeout=TIMEOUT, verify=False)
        if r.status_code != 200:
            return "no-robots"
        rp = urllib.robotparser.RobotFileParser()
        rp.set_url(robots_url)
        rp.parse(r.text.splitlines())
        return "allowed" if rp.can_fetch(USER_AGENT, url) else "disallowed"
    except Exception:
        return "no-robots"


# ── ease classification ───────────────────────────────────────────────────────

def classify(status: int, content_type: str, body: str, headers: dict,
             ease_hint: str = "") -> tuple:
    """Return (ease_actual, block_marker)."""
    ct  = content_type.lower()
    srv = headers.get("server", "").lower()
    cf  = headers.get("cf-ray", "")

    cf_challenge = any(k in body.lower() for k in ("just a moment", "cf-browser-verification", "cf_chl_"))
    captcha      = any(k in body.lower() for k in ("captcha", "recaptcha"))

    # determine block marker
    block = ""
    if status == 456:
        block = "http-456"
    elif cf_challenge:
        block = "cf-challenge"
    elif captcha:
        block = "captcha"
    elif status in (403, 429) and ("cloudflare" in srv or cf):
        block = "cloudflare"
    elif status in (403, 429):
        block = f"http-{status}"

    if status == 0:
        return "X", "dns-failure"

    if status in (403, 429, 456) or cf_challenge or captcha:
        return "E6", block

    if status == 401:
        return "E2", block

    if status in (404, 410):
        return "X", f"http-{status}"

    if status >= 500:
        return "X", f"http-{status}"

    if status == 400:
        if "json" in ct:
            # endpoint alive but needs auth/params — treat as E2
            return "E2", block
        if ease_hint in ("E1", "E2"):
            # API returning a generic 400 HTML error page (e.g. missing required params)
            return "E2", block

    if status in range(200, 300):
        if "json" in ct:
            return "E1", block
        if "rss" in ct or "atom" in ct or "xml" in ct:
            return "E3", block
        if "html" in ct:
            # JS shell: very short body that is mostly <script> tags
            if body.count("<script") > 4 and len(body.strip()) < 4000:
                return "E5", block
            return "E4", block
        # unknown content-type — sniff body
        stripped = body.strip()
        if stripped.startswith(("{", "[")):
            return "E1", block
        if stripped.startswith("<?xml") or "<rss" in body[:500]:
            return "E3", block
        return "E4", block

    # redirects or anything else
    return "E4", block


# ── single-source probe ───────────────────────────────────────────────────────

def probe(sess: requests.Session, url: str, ease_hint: str = "") -> dict:
    result = dict(probe_method="", http_status=0, content_type="",
                  ease_actual="X", block_marker="", notes_probe="",
                  _headers={}, _body="")

    def _do_get(extra_hdrs=None):
        hdrs = {"Range": RANGE_HDR}
        if extra_hdrs:
            hdrs.update(extra_hdrs)
        return sess.get(url, headers=hdrs, timeout=TIMEOUT,
                        allow_redirects=True, verify=False)

    try:
        r = sess.head(url, timeout=TIMEOUT, allow_redirects=True, verify=False)
        result["probe_method"]  = "HEAD"
        result["http_status"]   = r.status_code
        result["content_type"]  = r.headers.get("content-type", "")
        result["_headers"]      = dict(r.headers)

        ct = result["content_type"].lower()
        if r.status_code == 200 and any(k in ct for k in ("json", "rss", "xml")):
            # HEAD is enough for a clean 200 with structured content
            ease, marker = classify(r.status_code, result["content_type"], "", dict(r.headers), ease_hint)
            result["ease_actual"]  = ease
            result["block_marker"] = marker
            result["notes_probe"]  = f"{r.status_code} {result['content_type'][:50]}"
            return result

        # need body to classify
        rg = _do_get()
        result["probe_method"]  = "HEAD+GET_range"
        result["http_status"]   = rg.status_code
        result["content_type"]  = rg.headers.get("content-type", result["content_type"])
        result["_headers"]      = dict(rg.headers)
        result["_body"]         = rg.text[:2000]

    except requests.exceptions.SSLError:
        try:
            rg = _do_get()
            result["probe_method"]  = "GET_range(ssl-skip)"
            result["http_status"]   = rg.status_code
            result["content_type"]  = rg.headers.get("content-type", "")
            result["_headers"]      = dict(rg.headers)
            result["_body"]         = rg.text[:2000]
        except Exception as e:
            result["notes_probe"]   = f"ssl-error: {e}"
            result["block_marker"]  = "ssl-error"
            return result

    except requests.exceptions.ConnectionError as e:
        err = str(e).lower()
        if any(k in err for k in ("nodename", "name or service", "failed to establish", "getaddrinfo")):
            result["notes_probe"]  = "DNS failure"
            result["block_marker"] = "dns-failure"
        else:
            result["notes_probe"]  = f"connection error: {e}"
            result["block_marker"] = "connection-error"
        return result

    except Exception as e:
        result["notes_probe"]  = f"error: {e}"
        result["block_marker"] = "request-error"
        return result

    ease, marker = classify(
        result["http_status"],
        result["content_type"],
        result["_body"],
        result["_headers"],
        ease_hint,
    )
    result["ease_actual"]  = ease
    result["block_marker"] = marker

    snip = result["_body"][:80].replace("\n", " ").strip()
    ct50 = result["content_type"][:50]
    result["notes_probe"] = f"{result['http_status']} {ct50} | {snip}" if snip else f"{result['http_status']} {ct50}"

    return result


# ── feasibility.csv helpers ───────────────────────────────────────────────────

def read_done() -> dict:
    if not FEASIBILITY_CSV.exists():
        return {}
    with open(FEASIBILITY_CSV, newline="", encoding="utf-8") as f:
        return {row["name"]: row for row in csv.DictReader(f)}


def append_row(row: dict):
    exists = FEASIBILITY_CSV.exists()
    with open(FEASIBILITY_CSV, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FEASIBILITY_COLS)
        if not exists:
            w.writeheader()
        w.writerow({k: row.get(k, "") for k in FEASIBILITY_COLS})


def append_log(line: str):
    with open(LOG_PROBE_MD, "a", encoding="utf-8") as f:
        f.write(line + "\n")


# ── feasibility.md table regeneration ────────────────────────────────────────

TABLE_START = "<!-- probe-table-start -->"
TABLE_END   = "<!-- probe-table-end -->"


def regenerate_table(sources: list, done: dict):
    if not FEASIBILITY_MD.exists():
        return

    header = (
        "| name | kind | region | ease_hint | ease_actual | "
        "http_status | block_marker | robots | notes_probe | timestamp |"
    )
    sep = "|---|---|---|---|---|---|---|---|---|---|"
    rows = [header, sep]

    for src in sources:
        name = src["name"]
        d    = done.get(name, {})
        rows.append(
            f"| {name} | {src['kind']} | {src['region']} "
            f"| {src.get('ease_hint','')} | {d.get('ease_actual','')} "
            f"| {d.get('http_status','')} | {d.get('block_marker','')} "
            f"| {d.get('robots_position','')} "
            f"| {d.get('notes_probe','')[:60]} "
            f"| {d.get('timestamp','')[:16]} |"
        )

    table = "\n".join(rows)
    content = FEASIBILITY_MD.read_text(encoding="utf-8")

    if TABLE_START in content and TABLE_END in content:
        before = content[: content.index(TABLE_START) + len(TABLE_START)]
        after  = content[content.index(TABLE_END):]
        content = before + "\n" + table + "\n" + after
    else:
        content = content.rstrip() + f"\n\n{TABLE_START}\n{table}\n{TABLE_END}\n"

    FEASIBILITY_MD.write_text(content, encoding="utf-8")


# ── --ats mode ────────────────────────────────────────────────────────────────

def probe_ats(company: str, guesses: list):
    sess  = make_session()
    base  = company.lower().replace(" ", "")
    slugs = sorted({
        base,
        company.lower().replace(" ", "-"),
        base + "hr",
        "hr" + base,
    })

    targets = guesses if guesses else list(ATS_PATTERNS.keys())
    print(f"\n--- ATS probe: {company} ---")
    found = []

    for ats in targets:
        pattern = ATS_PATTERNS.get(ats)
        if not pattern:
            print(f"  Unknown ATS: {ats}")
            continue
        for slug in slugs:
            url = pattern.replace("{t}", slug)
            try:
                r    = sess.get(url, timeout=TIMEOUT, allow_redirects=True, verify=False)
                ct   = r.headers.get("content-type", "")
                snip = r.text[:150].replace("\n", " ")
                hit  = r.status_code == 200 and any(
                    k in r.text for k in ('"jobs"', '"offers"', '"postings"', "<job>", "<item>")
                )
                tag  = "✅" if hit else "  "
                print(f"  {tag} {ats:20} slug={slug:20} | {r.status_code} | {ct[:30]} | {snip[:60]}")
                if hit:
                    found.append({"ats": ats, "slug": slug, "url": url})
            except Exception as e:
                print(f"     {ats:20} slug={slug:20} | ERROR: {e}")
            time.sleep(0.5)

    if found:
        print("\n  Resolved:")
        for f in found:
            print(f"    {f['ats']} → {f['url']}")
    else:
        print("  No ATS endpoint resolved.")


# ── main ──────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="Scout source feasibility prober")
    parser.add_argument("--recheck", nargs="?", const="all", default=None, metavar="NAME",
                        help="Re-probe all sources or one by name")
    parser.add_argument("--ats", metavar="COMPANY",
                        help="Probe ATS endpoint patterns for a company name")
    parser.add_argument("--guess", nargs="+", metavar="ATS",
                        help="Restrict ATS systems to try (used with --ats)")
    args = parser.parse_args()

    if args.ats:
        probe_ats(args.ats, args.guess or [])
        return

    if not SOURCES_CSV.exists():
        print(f"ERROR: {SOURCES_CSV} not found", file=sys.stderr)
        sys.exit(1)

    sources      = list(csv.DictReader(open(SOURCES_CSV, encoding="utf-8")))
    done         = read_done()
    recheck_all  = args.recheck == "all"
    recheck_name = args.recheck if args.recheck and args.recheck != "all" else None
    ts_fmt       = "%Y-%m-%dT%H:%M:%S"
    sess         = make_session()

    n_dead = n_skipped = n_probed = 0
    print(f"Sources: {len(sources)} | Already done: {len(done)}\n")

    for src in sources:
        name   = src["name"]
        url    = src["url"]
        status_flag = src.get("status", "")
        is_dead     = status_flag == "dead"
        is_pattern  = src.get("kind", "") == "ats-pattern"
        is_known    = status_flag in ("verified", "partial")

        skip_reason = None
        if is_pattern:
            skip_reason = ("skipped-pattern", "URL template — use --ats <company> to probe a real slug")
        elif is_dead:
            skip_reason = ("skipped-dead", src.get("notes", "")[:120])
        elif is_known:
            skip_reason = (f"skipped-{status_flag}", src.get("notes", "")[:120])

        if skip_reason and not recheck_all and recheck_name != name:
            probe_method, notes = skip_reason
            if name not in done:
                row = {
                    **{k: src.get(k, "") for k in FEASIBILITY_COLS},
                    "robots_position": "",
                    "probe_method":    probe_method,
                    "http_status":     "",
                    "content_type":    "",
                    "ease_actual":     "X" if is_dead else src.get("ease_hint", ""),
                    "block_marker":    "confirmed-dead" if is_dead else "",
                    "notes_probe":     notes,
                    "timestamp":       datetime.now(timezone.utc).strftime(ts_fmt),
                }
                append_row(row)
                append_log(f"{row['timestamp']} | {probe_method} | {url} | — | {notes}")
                done[name] = row
            tag = "pattern" if is_pattern else ("dead" if is_dead else status_flag)
            print(f"  [{tag}]  {name}")
            if is_dead:
                n_dead += 1
            continue


        # already probed — skip unless recheck
        if name in done and not recheck_all and recheck_name != name:
            n_skipped += 1
            print(f"  [done]    {name}  (ease={done[name].get('ease_actual','')})")
            continue

        # live probe
        print(f"  [probe]   {name}  {url}")
        robots = check_robots(sess, url)
        p      = probe(sess, url, src.get("ease_hint", ""))
        ts     = datetime.now(timezone.utc).strftime(ts_fmt)

        row = {
            "name":            name,
            "kind":            src.get("kind", ""),
            "region":          src.get("region", ""),
            "url":             url,
            "ease_hint":       src.get("ease_hint", ""),
            "tos_flag":        src.get("tos_flag", ""),
            "robots_position": robots,
            "probe_method":    p["probe_method"],
            "http_status":     str(p["http_status"]),
            "content_type":    p["content_type"],
            "ease_actual":     p["ease_actual"],
            "block_marker":    p["block_marker"],
            "notes_probe":     p["notes_probe"][:120],
            "timestamp":       ts,
        }
        append_row(row)
        append_log(f"{ts} | {p['probe_method']} | {url} | {p['http_status']} | {p['notes_probe'][:80]}")
        done[name] = row
        n_probed  += 1

        status_tag = p["block_marker"] if p["block_marker"] else "ok"
        print(f"           → ease={p['ease_actual']}  http={p['http_status']}  [{status_tag}]")

        time.sleep(DELAY)

    regenerate_table(sources, done)

    print(f"\nDone.  {n_probed} probed · {n_skipped} already done · {n_dead} confirmed dead")
    print(f"CSV → {FEASIBILITY_CSV}")
    print(f"Log → {LOG_PROBE_MD}")
    print(f"MD  → {FEASIBILITY_MD}  (table regenerated)")


if __name__ == "__main__":
    main()
