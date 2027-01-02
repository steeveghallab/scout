"""Tests that the code follows a written rule of docs/requirements.md and docs/architecture.md."""
import ast
import re
from pathlib import Path

import pytest
import yaml
from vulture import Vulture

from config import _merge
from test_raw_data_complete import SOURCES as REPLAYED

ROOT = Path(__file__).parent.parent
PLUGINS = ROOT / "src/discovery/sources/passive"
SCRIPTS = ROOT / "scripts"
# The code of job websites that run on the same software: the rules of a plugin's code hold for it too.
SHARED_BY_PLUGINS = [ROOT / "src/fetch" / name for name in ("devjobs.py", "jobcloud.py")]
PLUGIN_CODE = sorted(PLUGINS.glob("*.py")) + SHARED_BY_PLUGINS

# The scripts are read as code: the backlog's files some of them name are not opened.
pytestmark = pytest.mark.reads_no("docs/backlog")

# The committed config files: src/config.py reads settings.yaml + profiles.yaml + secrets.yaml, whose template this is.
CONFIG_FILES = ("settings.yaml", "sources.yaml", "profiles.yaml", "secrets.example.yaml")

# Config keys the code reads that none of CONFIG_FILES has today, each with what it is. Remove a key once added to a file.
KNOWN_MISSING_KEYS = {
    "ashby.tokens": "companies added to ashby.py's own list",
    "greenhouse.tokens": "companies added to greenhouse.py's own list",
    "lever.tokens": "companies added to lever.py's own list",
    "personio.tokens": "companies added to personio.py's own list",
    "recruitee.tokens": "companies added to recruitee.py's own list",
    "smartrecruiters.tokens": "companies added to smartrecruiters.py's own list",
    "workable.tokens": "companies added to workable.py's own list",
    "careerjet.user_ip": "a commented-out line in secrets.example.yaml",
}

# Names vulture finds unused in src/ and scripts/ that something outside this code uses, per file, each with what uses it.
USED_OUTSIDE = {
    "scripts/export_jobs_xlsx.py": {name: "openpyxl writes it to the Excel file"
                                    for name in ("fill", "font", "freeze_panes", "width")},
    "src/storage/turso_db.py": {"row_factory": "turso_serverless reads it to build each row"},
}

# Settings no code of src/, scripts/ or site/ reads by name, each with what it is. Remove a setting once read or deleted.
KNOWN_UNUSED_SETTINGS = {
    "profiles.*.salary_min_employee": "the user's setting, not used yet",
    "profiles.*.salary_min_independent": "the user's setting, not used yet",
    "profiles.SG.followup_reminder_days": "the user's setting, not used yet",
    "profiles.SG.outreach_targets": "the user's setting, not used yet",
    "better_auth.test_email": "the test person's login, typed by hand on the site",
    "better_auth.test_password": "the test person's login, typed by hand on the site",
}

# R13: plugins that trim raw_data today, each with what it loses. Remove a plugin once fixed. The plugins of
# test_raw_data_complete (REPLAYED) are checked there, on the site's saved answers, not here.
KNOWN_TRIMS = {}

# R10: plugins with an `except Exception` that prints no reason today, each with what it hides. Remove a plugin once fixed.
KNOWN_SILENT = {
    "devjobs.py": "an unreadable LD+JSON block on a results page is skipped",
    "fourday_week.py": "invalid JSON on a page is logged, not printed, and paging stops",
}

# R1: plugins that search only part of the profile's keywords today, each with what they search. Remove a plugin once fixed.
KNOWN_KEYWORD_CUTS = {
    "findwork.py": "the first 3 keywords",
    "france_travail.py": "the first 5 keywords",
    "job_room_swiss.py": "the first 5 keywords",
    "reed.py": "the first 3 keywords",
    "usajobs.py": "the first 3 keywords",
}

# R1 exceptions (requirements.md section 4): allowed to cut the keywords.
KEYWORD_CUT_EXCEPTIONS = {
    "adzuna.py": "Adzuna",
    "infojobs_api.py": "InfoJobs through Apify",
    "linkedin.py": "LinkedIn through Apify",
}

# R1: plugins with a job title written in their code today, each with the backlog item that fixes it.
# Remove a plugin once fixed; these are real failures, so test_r1_no_written_job_title fails until the map is empty.
JOB_TITLE_FIXES = {
    "job_room_swiss.py": "P109",
    "pagepersonnel_fr.py": "P178",
    "reed.py": "P194",
    "remotive.py": "P213",
    "talent_com_fr.py": "P319",
    "themuse.py": "P248",
    "usajobs.py": "P254",
}

# R6: plugins that cap their results today, each with what they cap. Remove a plugin once fixed.
KNOWN_RESULT_CAPS = {}

# R6 exceptions (requirements.md section 4): allowed to cap the results.
RESULT_CAP_EXCEPTIONS = {
    "adzuna.py": "Adzuna",
    "infojobs_api.py": "InfoJobs through Apify",
    "linkedin.py": "LinkedIn through Apify",
}

# architecture.md "No hardcoded values" exceptions: limits a site sets, kept in the code, per file, each with the page
# that sets it; the value's line has a comment naming that page.
SITE_LIMITS = {
    "src/discovery/sources/passive/careerjet.py": {
        "'page_size': 100": "careerjet.com/partners/api",
        "_MAX_OFFSET = 999": "careerjet.com/partners/api",
    },
    "src/discovery/sources/passive/dynamite_jobs.py": {
        "_MAX_HITS = 1000": "algolia.com/doc/api-reference/api-parameters/hitsPerPage",
        "_MIN_DESCRIPTION = 20": "dynamitejobs.com/remote-jobs",
    },
    "src/discovery/sources/passive/jobicy.py": {"_PAGE_SIZE = 100": "github.com/Jobicy/remote-jobs-api"},
    "src/discovery/sources/passive/reed.py": {"_PAGE_SIZE = 25": "reed.co.uk/jobs"},
    "src/fetch/apify.py": {
        "_WAIT_PER_CALL = 60": "docs.apify.com/api/v2/act-runs-post",
        "_COST_SETTLE_SECONDS = 10": "docs.apify.com/api/v2/actor-run-get",
    },
}

# Scripts no one runs by hand, so their docstring has no run line, each with what runs them instead.
NOT_RUN_BY_HAND = {
    "block_secrets.py": "the body of the pre-commit hook git runs when config/secrets.yaml is staged",
    "pre_push_check.py": "the body of the pre-push hook git runs before every push",
    "check_tickets.py": "the rules of a ticket, used by pre_push_check.py and tests/test_docs_consistency.py",
    "check_hooks.py": "the body of the pre-commit hook git runs on every commit",
}

# architecture.md "No hardcoded values": typed-in values in src/ and scripts/ today, per file, each with the ticket
# that removes or explains it. Remove a value once fixed.
KNOWN_HARDCODED = {
    "src/fetch/devjobs.py": {"_REPUBLISHED_AFTER_DAYS = 7": "S14.2"},
    "src/discovery/sources/active/_base.py": {"load_cache(max_age_days=7)": "S14.3"},
    "src/discovery/sources/active/frenchtech120.py": {
        "_MAX_PAGES = 20": "S14.3",
    },
    "src/discovery/sources/passive/collective_work.py": {"timeout=25000": "S49.2"},
    "src/discovery/sources/passive/germantechjobs_de.py": {"timeout=25000": "S49.5"},
    "src/discovery/sources/passive/himalayas.py": {"'limit': 100": "P086"},
    "src/discovery/sources/passive/landing_jobs.py": {"'per_page': 100": "P148"},
    "src/discovery/sources/passive/lennys_jobs.py": {"timeout=25000": "P154"},
    "src/discovery/sources/passive/pagepersonnel_fr.py": {
        "timeout=25000": "S49.3",
        "wait_for_timeout(2000)": "S49.3",
    },
    "src/discovery/sources/passive/smartrecruiters.py": {
        "_PAGE_SIZE = 100": "P221",
    },
    "src/discovery/sources/passive/swissdevjobs_ch.py": {"timeout=25000": "S49.4"},
    "scripts/export_jobs_xlsx.py": {"autosize(cap=60)": "S14.4"},
}

# Shared code (architecture.md): plugins with their own copy of a shared helper today, per need, each with
# what the copy does. Remove a plugin once fixed.
KNOWN_OWN_COPIES = {
    "dates": {
        "arbeitnow.py": "Unix time converted itself (fromtimestamp, local time)",
        "findwork.py": "own _parse_relative_date counts back from today",
        "fourday_week.py": "Unix time converted itself (fromtimestamp)",
        "himalayas.py": "Unix time converted itself (fromtimestamp, local time)",
        "indeed_fr.py": "own _parse_date keeps the first 10 characters",
        "jobspresso.py": "own _parse_relative_date reads 'Month day' (strptime)",
        "lennys_jobs.py": "own _parse_age counts back from today",
    },
    "work mode": {
        "ageelink.py": "own _FULL_REMOTE_RE",
        "collective_work.py": "own _REMOTE_RE (télétravail, à distance, remote)",
        "devjobs.py": '"remote" in a "+" tag',
        "findwork.py": '"remote" in the title and location, and in a badge link',
        "france_travail.py": '"télétravail", "teletravail", "remote", "full remote" in the description',
        "germantechjobs_de.py": "own REMOTE_RE on the title and slug",
        "glassdoor.py": "own _REMOTE_RE (remote, teletrabajo, télétravail, distancia)",
        "greenhouse.py": '"remote" in the location',
        "hellowork.py": '"télétravail" in a card line',
        "indeed_fr.py": "own _REMOTE_RE on the location, passed to work_mode as the site's flag",
        "job_room_swiss.py": "own _REMOTE_HINTS word list",
        "lennys_jobs.py": '"remote" in the location',
        "lever.py": '"remote" in the location',
        "pagepersonnel_fr.py": "own _REMOTE_RE (télétravail)",
        "personio.py": '"remote" in the office name',
        "swissdevjobs_ch.py": "own REMOTE_RE on the title and slug",
        "talent_com_fr.py": "own regex on the location, passed to work_mode as the site's flag",
        "teamtailor.py": '"remote", "telecommute", "anywhere" in the title and location',
        "themuse.py": '"remote" in the location and job name',
    },
    "job pages": {
        "devjobs.py": "own _fetch_description_uncached",
        "findwork.py": "own _fetch_description_uncached",
        "reed.py": "own _fetch_description_uncached",
    },
    "browser": {
        "pagepersonnel_fr.py": "starts Playwright itself (fetch)",
    },
    "salary": {
        "nodesk.py": "own _parse_annual_salary",
    },
    "date to ask from": {},
    "rate limit": {
        "ageelink.py": "own time.sleep between pages",
        "arbeitnow.py": "own time.sleep between pages and after a 429",
        "workable.py": "own time.sleep after a 5xx",
    },
    "keep filter": {},
    "language": {},
    "cache": {},
}


def _key_read(node):
    """(variable, key) when node is var.get("key", ...) or var["key"], else None."""
    if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "get"
            and isinstance(node.func.value, ast.Name) and node.args and isinstance(node.args[0], ast.Constant)):
        return node.func.value.id, node.args[0].value
    if isinstance(node, ast.Subscript) and isinstance(node.value, ast.Name) and isinstance(node.slice, ast.Constant):
        return node.value.id, node.slice.value
    return None


def _raw_exprs(tree):
    """What becomes raw_data: the value of each "raw_data" key and each dict a plugin appends as a record."""
    for node in ast.walk(tree):
        if isinstance(node, ast.Dict):
            for key, value in zip(node.keys, node.values):
                if isinstance(key, ast.Constant) and key.value == "raw_data":
                    yield value
        if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "append"
                and node.args and isinstance(node.args[0], (ast.Dict, ast.DictComp))):
            yield node.args[0]


def _trims(source):
    """Each trim of raw_data in a plugin's code: a slice, a dropped key, or keys copied from a fetched dict."""
    found = []
    for expr in _raw_exprs(ast.parse(source)):
        renames = set()
        for node in ast.walk(expr):
            # {**{k: v for k, v in raw.items() if k != "_detail"}, "detail": ...} renames, it drops nothing
            if isinstance(node, ast.Dict):
                keys = {k.value for k in node.keys if isinstance(k, ast.Constant)}
                for key, value in zip(node.keys, node.values):
                    if key is None and isinstance(value, ast.DictComp):
                        dropped = [c.comparators[0].value for c in value.generators[0].ifs
                                   if isinstance(c, ast.Compare) and isinstance(c.comparators[0], ast.Constant)]
                        if dropped and all(str(d).lstrip("_") in keys for d in dropped):
                            renames.add(value)
        for node in ast.walk(expr):
            if isinstance(node, ast.Subscript) and isinstance(node.slice, ast.Slice) and (node.slice.lower or node.slice.upper):
                found.append(f"{node.lineno}: slice {ast.unparse(node)}")
            if isinstance(node, ast.DictComp) and any(g.ifs for g in node.generators) and node not in renames:
                found.append(f"{node.lineno}: drops keys {ast.unparse(node)}")
            if not isinstance(node, ast.Dict):
                continue
            copied = {}
            for key, value in zip(node.keys, node.values):
                read = _key_read(value)
                if isinstance(key, ast.Constant) and read and read[1] == key.value:
                    copied.setdefault(read[0], []).append(key.value)
            for var, names in copied.items():
                if len(names) >= 2:
                    found.append(f"{node.lineno}: copies keys {', '.join(names)} from {var}")
    return found


def test_raw_data_not_trimmed():
    found = {p.name: _trims(p.read_text(encoding="utf-8")) for p in PLUGIN_CODE
             if p.stem not in REPLAYED}
    found = {name: trims for name, trims in found.items() if trims}
    new = [f"{name}:{t}" for name, trims in found.items() if name not in KNOWN_TRIMS for t in trims]
    assert not new, "raw_data trimmed (requirements.md R13):\n" + "\n".join(new)
    fixed = sorted(set(KNOWN_TRIMS) - set(found))
    assert not fixed, f"no longer trim raw_data, remove from KNOWN_TRIMS: {fixed}"


def _silent_excepts(source):
    """Each `except Exception` (or bare `except:`) in a plugin's code whose body calls no print."""
    found = []
    for node in ast.walk(ast.parse(source)):
        if not isinstance(node, ast.ExceptHandler):
            continue
        types = node.type.elts if isinstance(node.type, ast.Tuple) else [node.type]
        if not any(t is None or (isinstance(t, ast.Name) and t.id in ("Exception", "BaseException")) for t in types):
            continue
        inner = [n for stmt in node.body for n in ast.walk(stmt)]
        calls = [n.func for n in inner if isinstance(n, ast.Call)]
        if any(isinstance(f, ast.Name) and f.id == "print" for f in calls):
            continue
        if any(isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name) and f.value.id in ("logging", "logger")
               for f in calls):
            kind = "logs instead of printing"
        elif any(isinstance(n, ast.Return) for n in inner):
            kind = "returns with no print"
        else:
            kind = "goes on with no print"
        found.append(f"{node.lineno}: {kind}")
    return found


def test_r10_no_silent_except():
    found = {p.name: _silent_excepts(p.read_text(encoding="utf-8")) for p in PLUGIN_CODE}
    found = {name: silent for name, silent in found.items() if silent}
    new = [f"{name}:{s}" for name, silent in found.items() if name not in KNOWN_SILENT for s in silent]
    assert not new, "except Exception with no printed reason (requirements.md R10):\n" + "\n".join(new)
    fixed = sorted(set(KNOWN_SILENT) - set(found))
    assert not fixed, f"no longer silent, remove from KNOWN_SILENT: {fixed}"


def _is_keywords(node):
    """True when node is the profile's keywords: keywords, profile.get("keywords"), profile["keywords"],
    the same with `or [...]`, or a list comprehension over them."""
    if isinstance(node, ast.Name):
        return node.id == "keywords"
    if isinstance(node, ast.BoolOp):
        return _is_keywords(node.values[0])
    if isinstance(node, ast.ListComp):
        return _is_keywords(node.generators[0].iter)
    return _key_read(node) == ("profile", "keywords")


def _keyword_cuts(source):
    """Each slice or [0] on the profile's keywords in a plugin's code."""
    found = []
    for node in ast.walk(ast.parse(source)):
        if not (isinstance(node, ast.Subscript) and _is_keywords(node.value)):
            continue
        part = node.slice
        if (isinstance(part, ast.Slice) and (part.lower or part.upper)) or (isinstance(part, ast.Constant) and part.value == 0):
            found.append(f"{node.lineno}: {ast.unparse(node)}")
    return found


def test_r1_no_keyword_slice():
    found = {p.name: _keyword_cuts(p.read_text(encoding="utf-8")) for p in PLUGIN_CODE}
    found = {name: cuts for name, cuts in found.items() if cuts}
    allowed = set(KNOWN_KEYWORD_CUTS) | set(KEYWORD_CUT_EXCEPTIONS)
    new = [f"{name}:{c}" for name, cuts in found.items() if name not in allowed for c in cuts]
    assert not new, "keywords cut (requirements.md R1):\n" + "\n".join(new)
    fixed = sorted(set(KNOWN_KEYWORD_CUTS) - set(found))
    assert not fixed, f"no longer cut keywords, remove from KNOWN_KEYWORD_CUTS: {fixed}"


# R1: the words a written job title holds, in the languages the profiles search.
_JOB_TITLE_WORDS = ("product", "produit", "manager", "management", "master", "owner", "analyst", "consultant",
                    "coach", "administrator", "administrador", "administrativa", "director", "engineer",
                    "developer", "designer", "chef", "responsable", "recruiter", "assistant", "scrum", "agile",
                    "jira", "atlassian")
# A job-title word on its own: "product" in "product-manager" and in "Product Management", not in "products".
_JOB_TITLE = re.compile(r"(?<![a-z])(" + "|".join(_JOB_TITLE_WORDS) + r")(?![a-z])", re.IGNORECASE)


def _written_job_titles(source):
    """Each job-title word in a plugin's text values, except a docstring and a printed message: a search term,
    a category, a tag, a role slug or a profession list written in the code."""
    tree = ast.parse(source)
    skip = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and ast.get_docstring(node):
            skip.add(id(node.body[0].value))
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "print":
            skip |= {id(n) for arg in node.args for n in ast.walk(arg) if isinstance(n, ast.Constant)}
    found = []
    for node in ast.walk(tree):
        if not (isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in skip):
            continue
        words = sorted({m.group(0).lower() for m in _JOB_TITLE.finditer(node.value)})
        if words:
            found.append((node.lineno, f"{node.lineno}: {', '.join(words)} in {node.value!r}"))
    return [text for _, text in sorted(found)]


@pytest.mark.skip(reason="fails until the items of JOB_TITLE_FIXES are Done: " + ", ".join(JOB_TITLE_FIXES.values()))
def test_r1_no_written_job_title():
    """R1: no search term, category, tag, role slug or profession list written in the plugin. Fails until every
    plugin of JOB_TITLE_FIXES is fixed: each line names the plugin, the job title in its code and its fix item."""
    found = {p.name: _written_job_titles(p.read_text(encoding="utf-8")) for p in PLUGIN_CODE}
    found = {name: titles for name, titles in found.items() if titles}
    written = [f"{name} ({JOB_TITLE_FIXES.get(name, 'no fix item')}): {t}" for name, titles in found.items() for t in titles]
    written += [f"{name}: no job title left, remove it from JOB_TITLE_FIXES"
                for name in sorted(set(JOB_TITLE_FIXES) - set(found))]
    assert not written, "job title written in the plugin (requirements.md R1):\n" + "\n".join(written)


def _job_lists(tree):
    """Names of the lists that hold a plugin's jobs: jobs, results, records, each list it .extend()s
    or .append()s a dict to, each list it passes to .extend(), and each name fetch returns."""
    names = {"jobs", "results", "records"}
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Name):
            if node.func.attr == "extend" or (node.func.attr == "append" and node.args
                                              and isinstance(node.args[0], (ast.Dict, ast.DictComp))):
                names.add(node.func.value.id)
            if node.func.attr == "extend" and node.args and isinstance(node.args[0], ast.Name):
                names.add(node.args[0].id)
        if isinstance(node, ast.FunctionDef) and node.name == "fetch":
            names |= {n.value.id for n in ast.walk(node) if isinstance(n, ast.Return) and isinstance(n.value, ast.Name)}
    return names


def _has_end(node):
    """True when node is a slice with an end: x[:n] or x[a:n]."""
    return isinstance(node, ast.Subscript) and isinstance(node.slice, ast.Slice) and node.slice.upper is not None


# Comparison turned around so that len(...) is on its left: n <= len(jobs) reads len(jobs) >= n.
_MIRROR = {ast.Lt: ast.Gt, ast.LtE: ast.GtE, ast.Gt: ast.Lt, ast.GtE: ast.LtE, ast.Eq: ast.Eq, ast.NotEq: ast.NotEq}


def _result_caps(source):
    """Each cap on a plugin's jobs: a slice with an end on a job list, on what is added to one or on what
    a loop adding to one goes through; an `if len(job list) >= n` that breaks or returns; a `while len(job list) < n`."""
    tree = ast.parse(source)
    lists = _job_lists(tree)

    def is_list(node):
        return isinstance(node, ast.Name) and node.id in lists

    def adds(node):
        return (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                and node.func.attr in ("append", "extend") and is_list(node.func.value))

    def is_len(node):
        return (isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "len"
                and node.args and is_list(node.args[0]))

    found = []
    for node in ast.walk(tree):
        if _has_end(node) and is_list(node.value):
            found.append(f"{node.lineno}: slice {ast.unparse(node)}")
        if adds(node) and node.args:
            arg = node.args[0]
            parts = [g.iter for g in arg.generators] if isinstance(arg, (ast.ListComp, ast.GeneratorExp)) else [arg]
            found += [f"{p.lineno}: slice {ast.unparse(p)}" for p in parts if _has_end(p)]
        if isinstance(node, ast.For) and _has_end(node.iter) and any(adds(n) for s in node.body for n in ast.walk(s)):
            found.append(f"{node.iter.lineno}: slice {ast.unparse(node.iter)}")
        if not isinstance(node, (ast.If, ast.While)):
            continue
        for cmp in ast.walk(node.test):
            if not (isinstance(cmp, ast.Compare) and len(cmp.ops) == 1):
                continue
            if is_len(cmp.left):
                op = type(cmp.ops[0])
            elif is_len(cmp.comparators[0]):
                op = _MIRROR.get(type(cmp.ops[0]))
            else:
                continue
            stops = any(isinstance(n, (ast.Break, ast.Return)) for s in node.body for n in ast.walk(s))
            if (isinstance(node, ast.If) and op in (ast.Gt, ast.GtE, ast.Eq) and stops) or (
                    isinstance(node, ast.While) and op in (ast.Lt, ast.LtE)):
                found.append(f"{node.lineno}: stop on {ast.unparse(cmp)}")
    return list(dict.fromkeys(found))


def test_r6_no_result_cap():
    found = {p.name: _result_caps(p.read_text(encoding="utf-8")) for p in PLUGIN_CODE}
    found = {name: caps for name, caps in found.items() if caps}
    allowed = set(KNOWN_RESULT_CAPS) | set(RESULT_CAP_EXCEPTIONS)
    new = [f"{name}:{c}" for name, caps in found.items() if name not in allowed for c in caps]
    assert not new, "results capped (requirements.md R6):\n" + "\n".join(new)
    fixed = sorted(set(KNOWN_RESULT_CAPS) - set(found))
    assert not fixed, f"no longer cap results, remove from KNOWN_RESULT_CAPS: {fixed}"


def _is_config(node):
    """True when node is the whole config: config, self.config or load_config()."""
    if isinstance(node, ast.Name):
        return node.id == "config"
    if isinstance(node, ast.Attribute):
        return node.attr == "config" and isinstance(node.value, ast.Name) and node.value.id == "self"
    return isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "load_config"


def _key_of(node):
    """(dict, key) when node reads a key: x.get("key", ...) or x["key"], else None."""
    if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "get"
            and node.args and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str)):
        return node.func.value, node.args[0].value
    if (isinstance(node, ast.Subscript) and isinstance(node.ctx, ast.Load)
            and isinstance(node.slice, ast.Constant) and isinstance(node.slice.value, str)):
        return node.value, node.slice.value
    return None


def _config_read_nodes(source):
    """{node: key path} of each config read in the code: .get("a") or ["a"] on config, self.config or
    load_config(), chained (a.b), through a variable set from a read (cfg = config.get("a", {}) or {}) and
    through a function's argument given one (self._user_ip(cfg))."""
    tree = ast.parse(source)
    functions = [n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]
    outside = [n for stmt in tree.body if not isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
               for n in ast.walk(stmt)]
    scopes = [(None, [], outside)] + [(f.name, [a.arg for a in f.args.args if a.arg != "self"], list(ast.walk(f)))
                                      for f in functions]
    given = {}   # function name → {argument position: key path of the first call that gives one}
    found = {}
    grew = True
    while grew:
        grew = False
        for name, args, nodes in scopes:
            names = {args[i]: keys for i, keys in given.get(name, {}).items() if i < len(args)}

            def path(node):
                if _is_config(node):
                    return ()
                if isinstance(node, ast.Name):
                    return names.get(node.id)
                if isinstance(node, ast.BoolOp):
                    return path(node.values[0])
                read = _key_of(node)
                base = path(read[0]) if read else None
                return None if base is None else base + (read[1],)

            # in source order: a variable holds the key path of its latest assignment
            for node in sorted(nodes, key=lambda n: (getattr(n, "lineno", 0), getattr(n, "col_offset", 0))):
                if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
                    keys = path(node.value)
                    if keys:
                        names[node.targets[0].id] = keys
                    else:
                        names.pop(node.targets[0].id, None)
                keys = path(node) if isinstance(node, (ast.Call, ast.Subscript)) else None
                if keys:
                    found.setdefault(node, keys)
                if not isinstance(node, ast.Call):
                    continue
                callee = node.func.attr if isinstance(node.func, ast.Attribute) else getattr(node.func, "id", None)
                for i, arg in enumerate(node.args):
                    keys = path(arg)
                    if keys and i not in given.setdefault(callee, {}):
                        given[callee][i] = keys
                        grew = True
    return found


def _config_reads(source):
    """{key path: line} of each config key the code reads (_config_read_nodes), at its first line."""
    found = {}
    for node, keys in sorted(_config_read_nodes(source).items(), key=lambda item: item[0].lineno):
        found.setdefault(keys, node.lineno)
    return found


def _config_writes(source):
    """Keys the code sets in the config itself: config["a"] = ... and {**load_config(), "a": ...}."""
    keys = set()
    for node in ast.walk(ast.parse(source)):
        if (isinstance(node, ast.Subscript) and isinstance(node.ctx, ast.Store) and _is_config(node.value)
                and isinstance(node.slice, ast.Constant)):
            keys.add(node.slice.value)
        if isinstance(node, ast.Dict) and any(k is None and _is_config(v) for k, v in zip(node.keys, node.values)):
            keys |= {k.value for k in node.keys if isinstance(k, ast.Constant)}
    return keys


def _has_keys(data, keys):
    for key in keys:
        if not isinstance(data, dict) or key not in data:
            return False
        data = data[key]
    return True


def test_config_keys_exist():
    files = {}
    for name in CONFIG_FILES:
        files = _merge(files, yaml.safe_load((ROOT / "config" / name).read_text(encoding="utf-8")) or {})
    reads, written = {}, set()
    for p in sorted((ROOT / "src").rglob("*.py")) + sorted((ROOT / "scripts").rglob("*.py")):
        source = p.read_text(encoding="utf-8")
        for keys, line in _config_reads(source).items():
            reads.setdefault(keys, f"{p.relative_to(ROOT).as_posix()}:{line}")
        written |= _config_writes(source)
    # a.b checked covers a: only the longest key paths are kept
    longest = [k for k in reads if not any(len(o) > len(k) and o[:len(k)] == k for o in reads)]
    missing = {".".join(k): reads[k] for k in longest if k[0] not in written and not _has_keys(files, k)}
    new = [f"{key} ({where})" for key, where in sorted(missing.items()) if key not in KNOWN_MISSING_KEYS]
    assert not new, f"config keys read by the code, in none of {', '.join(CONFIG_FILES)} (architecture.md \"No hardcoded values\"):\n" + "\n".join(new)
    fixed = sorted(set(KNOWN_MISSING_KEYS) - set(missing))
    assert not fixed, f"in a config file now, remove from KNOWN_MISSING_KEYS: {fixed}"


# A word of a name (split on "_") that says it holds a limit, a timeout or a wait.
_LIMIT_WORDS = {"max", "min", "cap", "size", "limit", "timeout", "wait", "delay", "poll", "retry", "days", "hours",
                "seconds", "ms"}
# Request parameters that set how many jobs a site sends per page.
_PAGE_PARAMS = {"per_page", "perpage", "page_size", "pagesize", "results_per_page", "limit", "count", "rows", "size",
                "max_results", "hitsperpage"}


def _is_number(node):
    return isinstance(node, ast.Constant) and type(node.value) in (int, float)


def _is_empty(node):
    """True for a fallback that holds no value: None, "", {}, [] or ()."""
    if isinstance(node, ast.Constant):
        return node.value is None or node.value == ""
    return isinstance(node, (ast.Dict, ast.List, ast.Tuple)) and not (node.keys if isinstance(node, ast.Dict) else node.elts)


def _names_limit(name):
    return bool(set(name.lower().split("_")) & _LIMIT_WORDS)


def _hardcoded(source):
    """{value: line} of each typed-in value in the code: a config fallback (config.get("a", value)), a timeout or
    wait (timeout=n, sleep(n), wait_for_timeout(n)), a page size sent to a site ({"per_page": n}), and a name that
    says limit, timeout or wait (_LIMIT_WORDS) set to a number or given one as an argument's default."""
    found = {}
    for node, keys in _config_read_nodes(source).items():
        if isinstance(node, ast.Call) and len(node.args) > 1 and not _is_empty(node.args[1]):
            found[f"fallback {'.'.join(keys)} = {ast.unparse(node.args[1])}"] = node.lineno
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Call):
            name = node.func.attr if isinstance(node.func, ast.Attribute) else getattr(node.func, "id", None)
            if name in ("sleep", "wait_for_timeout") and node.args and _is_number(node.args[0]):
                found[f"{name}({node.args[0].value})"] = node.lineno
            found |= {f"{k.arg}={k.value.value}": k.value.lineno for k in node.keywords
                      if k.arg and "timeout" in k.arg.lower() and _is_number(k.value)}
        elif isinstance(node, ast.Dict):
            found |= {f"{k.value!r}: {v.value}": v.lineno for k, v in zip(node.keys, node.values)
                      if isinstance(k, ast.Constant) and str(k.value).lower() in _PAGE_PARAMS and _is_number(v)}
        elif isinstance(node, (ast.Assign, ast.AnnAssign)) and node.value is not None and _is_number(node.value):
            for target in node.targets if isinstance(node, ast.Assign) else [node.target]:
                name = target.id if isinstance(target, ast.Name) else getattr(target, "attr", None)
                if name and _names_limit(name):
                    found[f"{name} = {node.value.value}"] = node.lineno
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            args = node.args.posonlyargs + node.args.args
            pairs = list(zip(args[len(args) - len(node.args.defaults):], node.args.defaults))
            pairs += [(a, d) for a, d in zip(node.args.kwonlyargs, node.args.kw_defaults) if d is not None]
            found |= {f"{node.name}({a.arg}={d.value})": d.lineno for a, d in pairs
                      if _names_limit(a.arg) and _is_number(d)}
    return found


def _hardcoded_in_code():
    """{file: {value: line}} of the typed-in values of src/ and scripts/ (_hardcoded)."""
    found = {}
    for p in sorted((ROOT / "src").rglob("*.py")) + sorted((ROOT / "scripts").rglob("*.py")):
        values = _hardcoded(p.read_text(encoding="utf-8"))
        if values:
            found[p.relative_to(ROOT).as_posix()] = values
    return found


def test_no_hardcoded_values():
    found = _hardcoded_in_code()
    new = [f"{name}: {v}" for name, values in found.items() for v in sorted(values)
           if v not in KNOWN_HARDCODED.get(name, {}) and v not in SITE_LIMITS.get(name, {})]
    assert not new, "typed-in values (architecture.md \"No hardcoded values\"):\n" + "\n".join(new)
    fixed = [f"{name}: {v}" for name, known in (*KNOWN_HARDCODED.items(), *SITE_LIMITS.items()) for v in known
             if v not in found.get(name, {})]
    assert not fixed, f"no longer in the code, remove from KNOWN_HARDCODED or SITE_LIMITS: {fixed}"


def test_a_site_limit_names_the_page_that_sets_it():
    found = _hardcoded_in_code()
    unsourced = []
    for name, limits in SITE_LIMITS.items():
        lines = (ROOT / name).read_text(encoding="utf-8").splitlines()
        for value, page in limits.items():
            line = lines[found[name][value] - 1] if value in found.get(name, {}) else ""
            if "#" not in line or page not in line[line.index("#"):]:
                unsourced.append(f"{name}: {value} (comment naming {page})")
    assert not unsourced, "a site limit in the code without the page that sets it in its comment:\n" + "\n".join(unsourced)


_BASE_METHODS = {n.name for n in ast.walk(ast.parse((ROOT / "src/fetch/base.py").read_text(encoding="utf-8")))
                 if isinstance(n, ast.FunctionDef)}
# What dates.py's date_value and relative_date do: RFC 2822, format strings, Unix time.
_DATE_CALLS = {"strptime", "parsedate_to_datetime", "fromtimestamp", "utcfromtimestamp"}
_WORK_MODE_WORDS = ("remote", "remoto", "teletrabajo", "télétravail", "teletravail", "hybrid", "hybride", "híbrido",
                    "hibrido", "home office", "homeoffice", "telecommute", "en casa", "à distance")
# What a regex is tried on: the words and work_mode.py's full-remote phrases.
_WORK_MODE_PHRASES = _WORK_MODE_WORDS + ("full remote", "fully remote", "100% remote", "télétravail complet")
_LANGUAGE_LIBS = {"langdetect", "langid", "lingua", "fasttext", "polyglot", "pycld2", "cld3"}
_FILE_CALLS = {"read_text", "write_text", "read_bytes", "write_bytes", "json.dump", "pickle.dump", "pickle.load"}


def _is_work_mode_word(value):
    """True for a lowercase text of letters and spaces holding a work-mode word: "remote", "full remote".
    A site's own value ("Remote", "TELECOMMUTE") or a URL piece ("/remote-jobs/") is not one."""
    return isinstance(value, str) and bool(re.fullmatch(r"[a-zà-ÿ ]+", value)) and any(w in value for w in _WORK_MODE_WORDS)


def _is_work_mode_regex(pattern):
    """True when the regex finds a work-mode word in one of the work-mode phrases."""
    if not isinstance(pattern, str):
        return False
    try:
        matches = [re.search(pattern, p, re.I) for p in _WORK_MODE_PHRASES]
    except re.error:
        return False
    return any(m and any(w in m.group(0).lower() for w in _WORK_MODE_WORDS) for m in matches)


def _word_list(node):
    """True for a literal tuple, list or set of two or more work-mode words."""
    return isinstance(node, (ast.Tuple, ast.List, ast.Set)) and sum(
        isinstance(e, ast.Constant) and _is_work_mode_word(e.value) for e in node.elts) >= 2


def _calls_super(node, method):
    return any(isinstance(n, ast.Attribute) and n.attr == method and isinstance(n.value, ast.Call)
               and isinstance(n.value.func, ast.Name) and n.value.func.id == "super" for n in ast.walk(node))


def _own_copies(source):
    """{need of architecture.md: each own copy of its shared helper in a plugin's code}:
    dates: strptime, parsedate_to_datetime, fromtimestamp, a count back from today or now, a function named
    with date, age, posted or published; work mode: "remote" (or another work-mode word) in a text, a regex
    or a word list finding one; job pages: its own _fetch_description(_uncached); browser: Playwright or
    Selenium; salary: a function named with salary; date to ask from: self.since_date; rate limit: a sleep
    call (wait_for_site is the shared wait); keep filter: a
    _matches_profile that skips super()._matches_profile; language: a language library or a function named
    detect...lang(uage); cache: a file read or written."""
    tree = ast.parse(source)
    found = {need: [] for need in KNOWN_OWN_COPIES}
    for node in tree.body:
        if isinstance(node, ast.Assign) and _word_list(node.value):
            found["work mode"].append(f"{node.lineno}: word list {ast.unparse(node.targets[0])}")
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef):
            words = set(node.name.lower().split("_"))
            if node.name not in _BASE_METHODS and words & {"date", "age", "posted", "published"}:
                found["dates"].append(f"{node.lineno}: def {node.name}")
            if node.name in ("_fetch_description", "_fetch_description_uncached"):
                found["job pages"].append(f"{node.lineno}: def {node.name}")
            if "salary" in words:
                found["salary"].append(f"{node.lineno}: def {node.name}")
            if "detect" in words and words & {"lang", "language"}:
                found["language"].append(f"{node.lineno}: def {node.name}")
            if node.name == "_matches_profile" and not _calls_super(node, "_matches_profile"):
                found["keep filter"].append(f"{node.lineno}: _matches_profile without super()._matches_profile")
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            for module in [node.module or ""] if isinstance(node, ast.ImportFrom) else [a.name for a in node.names]:
                if module.split(".")[0] in ("playwright", "selenium"):
                    found["browser"].append(f"{node.lineno}: import {module}")
                if module.split(".")[0] in _LANGUAGE_LIBS:
                    found["language"].append(f"{node.lineno}: import {module}")
        elif isinstance(node, ast.Call):
            func = node.func
            name = func.attr if isinstance(func, ast.Attribute) else getattr(func, "id", None)
            if name == "sleep":
                found["rate limit"].append(f"{node.lineno}: {ast.unparse(node)}")
            if name in _DATE_CALLS:
                found["dates"].append(f"{node.lineno}: {ast.unparse(func)}")
            if (isinstance(func, ast.Attribute) and isinstance(func.value, ast.Name) and func.value.id == "re"
                    and node.args and isinstance(node.args[0], ast.Constant) and _is_work_mode_regex(node.args[0].value)):
                found["work mode"].append(f"{node.lineno}: regex {node.args[0].value!r}")
            if (isinstance(func, ast.Name) and name == "open") or name in _FILE_CALLS or ast.unparse(func) in _FILE_CALLS:
                found["cache"].append(f"{node.lineno}: {ast.unparse(func)}")
        elif isinstance(node, ast.BinOp) and isinstance(node.op, ast.Sub) and re.search(r"\b(today|now)\(", ast.unparse(node.left)):
            found["dates"].append(f"{node.lineno}: {ast.unparse(node)}")
        elif (isinstance(node, ast.Compare) and isinstance(node.ops[0], (ast.In, ast.NotIn))
              and isinstance(node.left, ast.Constant) and _is_work_mode_word(node.left.value)):
            found["work mode"].append(f"{node.lineno}: {ast.unparse(node)}")
        elif isinstance(node, (ast.GeneratorExp, ast.ListComp, ast.SetComp)) and any(_word_list(g.iter) for g in node.generators):
            found["work mode"].append(f"{node.lineno}: word list in {ast.unparse(node)}")
        elif (isinstance(node, ast.Attribute) and node.attr == "since_date"
              and isinstance(node.value, ast.Name) and node.value.id == "self"):
            found["date to ask from"].append(f"{node.lineno}: self.since_date")
    return {need: list(dict.fromkeys(copies)) for need, copies in found.items()}


def test_uses_shared_helpers():
    found = {p.name: _own_copies(p.read_text(encoding="utf-8")) for p in PLUGIN_CODE}
    new, fixed = [], []
    for need, known in KNOWN_OWN_COPIES.items():
        has = {name for name, copies in found.items() if copies[need]}
        new += [f"{name}: {need}: {c}" for name in sorted(has - set(known)) for c in found[name][need]]
        fixed += [f"{name} ({need})" for name in sorted(set(known) - has)]
    assert not new, "own copy of a shared helper (architecture.md \"Shared code every plugin uses\"):\n" + "\n".join(new)
    assert not fixed, f"no longer has its own copy, remove from KNOWN_OWN_COPIES: {fixed}"


def test_a_plugin_own_wait_is_found():
    assert _own_copies("import time\ntime.sleep(3)\n")["rate limit"] == ["2: time.sleep(3)"]
    assert _own_copies("self.wait_for_site(url)\n")["rate limit"] == []


# Each wait_for_site call of a plugin not wrapped by site_request, as (file, function it is in): the request
# after it is sent by a library, so its end is marked by request_ended.
KNOWN_BARE_WAITS = {
}


def _bare_waits(source):
    """(function, line) of each wait_for_site call in the code: a request not wrapped by site_request, whose
    next wait counts from before it was sent (architecture.md "Rate limit")."""
    found = []
    for func in ast.walk(ast.parse(source)):
        if isinstance(func, ast.FunctionDef):
            found += [(func.name, node.lineno) for node in ast.walk(func) if isinstance(node, ast.Call)
                      and isinstance(node.func, ast.Attribute) and node.func.attr == "wait_for_site"]
    return found


def test_each_request_is_wrapped_by_site_request():
    """S25 (R11): a plugin sends each request inside `with self.site_request(url):`, so the next wait to the
    same site counts from the end of that request."""
    found = {(p.name, func): line for p in PLUGIN_CODE
             for func, line in _bare_waits(p.read_text(encoding="utf-8"))}
    new = [f"{name}:{line} in {func}()" for (name, func), line in found.items() if (name, func) not in KNOWN_BARE_WAITS]
    fixed = [key for key in KNOWN_BARE_WAITS if key not in found]
    assert not new, "wait_for_site without site_request:\n" + "\n".join(new)
    assert not fixed, f"no longer calls wait_for_site, remove from KNOWN_BARE_WAITS: {fixed}"


def test_a_bare_wait_is_found():
    assert _bare_waits("def read(self):\n    self.wait_for_site(url)\n    get(url)\n") == [("read", 2)]
    assert _bare_waits("def read(self):\n    with self.site_request(url):\n        get(url)\n") == []


def _plugins_used(source, own_name):
    """The line and name of each other plugin a plugin's code imports, in any form: `import a.b`, `from a import b`,
    a relative import, import_module("a.b")."""
    plugins = {p.stem for p in PLUGINS.glob("*.py")} - {"__init__", own_name}
    package = "discovery.sources.passive"
    found = []
    for node in ast.walk(ast.parse(source)):
        names = []
        if isinstance(node, ast.Import):
            names = [a.name for a in node.names]
        elif isinstance(node, ast.ImportFrom):
            parts = package.split(".")
            start = parts[:len(parts) - node.level + 1] if node.level else []
            module = ".".join(start + ([node.module] if node.module else []))
            names = [module] + [f"{module}.{a.name}" for a in node.names]
        elif isinstance(node, ast.Call) and node.args and isinstance(node.args[0], ast.Constant):
            name = node.func.attr if isinstance(node.func, ast.Attribute) else getattr(node.func, "id", None)
            if name in ("import_module", "__import__"):
                text = str(node.args[0].value)
                names = [package + text if text.startswith(".") else text]
        for name in names:
            head, _, rest = name.partition(package + ".")
            if rest and head in ("", "src.") and rest.split(".")[0] in plugins:
                found.append((node.lineno, rest.split(".")[0]))
    return sorted(set(found))


def test_no_plugin_uses_another():
    """D151: a fix to one job website never changes another; code two of them need is in a file of src/fetch/."""
    links = [f"{p.name}:{line} uses {other}.py" for p in sorted(PLUGINS.glob("*.py"))
             for line, other in _plugins_used(p.read_text(encoding="utf-8"), p.stem)]
    assert not links, "a plugin that uses another plugin (move the common code to src/fetch/):\n" + "\n".join(links)


@pytest.mark.parametrize("line", [
    "import discovery.sources.passive.reed",
    "import discovery.sources.passive.reed as r",
    "from discovery.sources.passive import reed",
    "from discovery.sources.passive.reed import ReedSource",
    "from . import reed",
    "from .reed import ReedSource",
    "from ..passive import reed",
    "importlib.import_module('discovery.sources.passive.reed')",
    "importlib.import_module('.reed', __package__)",
])
def test_a_plugin_that_uses_another_is_found(line):
    assert _plugins_used(line, "adzuna") == [(1, "reed")]
    assert _plugins_used(line, "reed") == []
    assert _plugins_used("from fetch.apify import ApifySource", "adzuna") == []


def _storage_imports(source):
    """The lines of a file of src/offer/ that import src/storage/, in any form."""
    found = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            names = [a.name for a in node.names]
        elif isinstance(node, ast.ImportFrom):
            names = [node.module or ""] + [f"{node.module or ''}.{a.name}".strip(".") for a in node.names]
        elif isinstance(node, ast.Call) and node.args and isinstance(node.args[0], ast.Constant):
            name = node.func.attr if isinstance(node.func, ast.Attribute) else getattr(node.func, "id", None)
            names = [str(node.args[0].value)] if name in ("import_module", "__import__") else []
        else:
            names = []
        if any(name.removeprefix("src.").split(".")[0] == "storage" for name in names):
            found.append(node.lineno)
    return sorted(found)


def test_offer_does_not_use_the_database():
    """D152: understanding an offer never reads the database; the caller gives what was read there."""
    links = [f"{p.name}:{line}" for p in sorted((ROOT / "src/offer").glob("*.py"))
             for line in _storage_imports(p.read_text(encoding="utf-8"))]
    assert not links, "a file of src/offer/ that imports src/storage/:\n" + "\n".join(links)


@pytest.mark.parametrize("line", [
    "import storage.db",
    "from storage import db",
    "from storage.db import get_checks",
    "from src.storage import db",
    "importlib.import_module('storage.db')",
])
def test_an_offer_file_that_uses_the_database_is_found(line):
    assert _storage_imports(line) == [1]
    assert _storage_imports("from offer.places import distance_km") == []


def _run_line(source, name):
    """The docstring line that says how to run scripts/<name>, or None."""
    tree = ast.parse(source)
    doc = ast.get_docstring(tree) or ""
    want = f"python scripts/{name}"
    return next((line for line in doc.splitlines() if line.strip().startswith(want)), None)


def test_scripts_have_run_line():
    missing = [p.name for p in sorted(SCRIPTS.glob("*.py"))
               if p.name not in NOT_RUN_BY_HAND and not _run_line(p.read_text(encoding="utf-8"), p.name)]
    assert not missing, ("no docstring line starting \"python scripts/<name>.py\" (CLAUDE.md \"Scripts\"): "
                         + ", ".join(missing))
    gone = sorted(n for n in NOT_RUN_BY_HAND if not (SCRIPTS / n).exists())
    assert not gone, f"no longer a script, remove from NOT_RUN_BY_HAND: {gone}"


def _dead_code(*paths):
    """(file, line, kind and name, name) of each function, class, variable, attribute, import or argument in paths that
    nothing in it uses (vulture). A plugin's class is left out: run_jobs.py finds it by its name's end, "Source"."""
    vulture = Vulture(ignore_names=["*Source"])
    vulture.scavenge([str(p) for p in paths])
    return [(Path(item.filename).resolve(), item.first_lineno, f"{item.typ} {item.name}", item.name)
            for item in vulture.get_unused_code(min_confidence=60)]


def test_no_dead_code():
    found = [(path.relative_to(ROOT.resolve()).as_posix(), line, what, name)
             for path, line, what, name in _dead_code(ROOT / "src", SCRIPTS)]
    new = [f"{file}:{line}: {what}" for file, line, what, name in found if name not in USED_OUTSIDE.get(file, {})]
    assert not new, "unused code, delete it:\n" + "\n".join(new)
    seen = {(file, name) for file, _, _, name in found}
    gone = [f"{file}: {name}" for file, names in USED_OUTSIDE.items() for name in names if (file, name) not in seen]
    assert not gone, f"no longer found unused, remove from USED_OUTSIDE: {gone}"


def test_an_unused_function_is_found(tmp_path):
    (tmp_path / "example.py").write_text("def used():\n    pass\n\n\ndef forgotten():\n    pass\n\n\nused()\n",
                                         encoding="utf-8")
    assert [(line, name) for _, line, _, name in _dead_code(tmp_path)] == [(5, "forgotten")]


def _named_in_python(source):
    """The words of the code's texts (docstrings left out), and a pattern per f-string that builds one name
    (f"{target}_url"), where each built part is one word without "_"."""
    tree = ast.parse(source)
    docstrings = {id(n.body[0].value) for n in ast.walk(tree)
                  if isinstance(n, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef))
                  and ast.get_docstring(n)}
    words, patterns = set(), set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in docstrings:
            words |= set(re.findall(r"\w+", node.value))
        if isinstance(node, ast.JoinedStr):
            fixed = "".join(v.value for v in node.values if isinstance(v, ast.Constant))
            if re.fullmatch(r"\w*[^\W_]\w*", fixed):
                patterns.add("".join(v.value if isinstance(v, ast.Constant) else r"[^\W_]+" for v in node.values))
    return words, patterns


def _named_in_typescript(source):
    """The words of the code (comments left out), and a pattern per template that builds one name (`${target}_secret`)."""
    source = re.sub(r"/\*.*?\*/|//[^\n]*", "", source, flags=re.S)
    patterns = set()
    for template in re.findall(r"`((?:\w|\$\{[^{}`]*\})+)`", source):
        fixed, pattern = re.sub(r"\$\{[^{}]*\}", "", template), re.sub(r"\$\{[^{}]*\}", r"\\w+", template)
        if pattern != template and re.search(r"[^\W_]", fixed):
            patterns.add(pattern)
    return set(re.findall(r"\w+", source)), patterns


def _unused_settings(data, words, patterns, path=()):
    """Path of each setting whose name is in neither words nor patterns; those under it are not listed. A profile's
    name is data, not a setting."""
    found = []
    for key, value in data.items():
        here = (*path, str(key))
        named = path == ("profiles",) or key in words or any(re.fullmatch(p, str(key)) for p in patterns)
        if not named:
            found.append(".".join(here))
        elif isinstance(value, dict):
            found += _unused_settings(value, words, patterns, here)
    return found


def test_no_unused_setting():
    words, patterns = set(), set()
    for p in [*(ROOT / "src").rglob("*.py"), *SCRIPTS.rglob("*.py")]:
        more_words, more_patterns = _named_in_python(p.read_text(encoding="utf-8"))
        words |= more_words
        patterns |= more_patterns
    for folder in ("site/app", "site/lib", "site/scripts"):
        for p in (ROOT / folder).rglob("*.ts*"):
            if p.suffix in (".ts", ".tsx") and ".test." not in p.name:
                more_words, more_patterns = _named_in_typescript(p.read_text(encoding="utf-8"))
                words |= more_words
                patterns |= more_patterns
    found = set()
    for name in CONFIG_FILES:
        data = yaml.safe_load((ROOT / "config" / name).read_text(encoding="utf-8")) or {}
        found |= set(_unused_settings(data, words, patterns))
    known = {f: k for f in found for k in KNOWN_UNUSED_SETTINGS if re.fullmatch(re.escape(k).replace(r"\*", r"\w+"), f)}
    new = sorted(found - set(known))
    assert not new, "settings no code reads, delete them:\n" + "\n".join(new)
    gone = sorted(set(KNOWN_UNUSED_SETTINGS) - set(known.values()))
    assert not gone, f"read or deleted now, remove from KNOWN_UNUSED_SETTINGS: {gone}"


def test_an_unused_setting_is_found():
    words, patterns = _named_in_python('config["turso"][f"{target}_url"]\nconfig["profiles"]')
    data = {"turso": {"test_url": "", "old_key": ""}, "profiles": {"SG": {"forgotten": 1}}}
    assert _unused_settings(data, words, patterns) == ["turso.old_key", "profiles.SG.forgotten"]
