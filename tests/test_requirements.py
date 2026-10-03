"""Tests that read the plugin code for rules of docs/requirements.md."""
import ast
from pathlib import Path

ROOT = Path(__file__).parent.parent
PLUGINS = ROOT / "src" / "discovery" / "sources" / "passive"

# R13: plugins that trim raw_data today, each with what it loses. Remove a plugin once fixed.
KNOWN_TRIMS = {
    "fourday_week.py": "record is 9 fields built from the API job; the rest of the JSON is lost",
    "paradigma_digital.py": "record copies 5 fields of the page's JobPosting data",
    "wellfound.py": "record drops the __typename key",
}

# R10: plugins with an `except Exception` that prints no reason today, each with what it hides. Remove a plugin once fixed.
KNOWN_SILENT = {
    "fourday_week.py": "invalid JSON on a page is logged, not printed, and paging stops",
    "germantechjobs_de.py": "an unreadable LD+JSON block on a results page is skipped",
    "remote_es_list.py": "invalid JSON on a page is logged, not printed, and paging stops",
    "swissdevjobs_ch.py": "an unreadable LD+JSON block on a results page is skipped",
    "weworkremotely.py": "an RSS date that cannot be parsed is cut to its first 10 characters",
}

# R1: plugins that search only part of the profile's keywords today, each with what they search. Remove a plugin once fixed.
KNOWN_KEYWORD_CUTS = {
    "findwork.py": "the first 3 keywords",
    "france_travail.py": "the first 5 keywords",
    "indeed_fr.py": "the first keyword only",
    "job_room_swiss.py": "the first 5 keywords",
    "reed.py": "the first 3 keywords",
    "usajobs.py": "the first 3 keywords",
}

# R1 exceptions (requirements.md section 4): allowed to cut the keywords.
KEYWORD_CUT_EXCEPTIONS = {
    "adzuna.py": "Adzuna",
    "infojobs_api.py": "InfoJobs through Apify",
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
    found = {p.name: _trims(p.read_text(encoding="utf-8")) for p in sorted(PLUGINS.glob("*.py"))}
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
    found = {p.name: _silent_excepts(p.read_text(encoding="utf-8")) for p in sorted(PLUGINS.glob("*.py"))}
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
    found = {p.name: _keyword_cuts(p.read_text(encoding="utf-8")) for p in sorted(PLUGINS.glob("*.py"))}
    found = {name: cuts for name, cuts in found.items() if cuts}
    allowed = set(KNOWN_KEYWORD_CUTS) | set(KEYWORD_CUT_EXCEPTIONS)
    new = [f"{name}:{c}" for name, cuts in found.items() if name not in allowed for c in cuts]
    assert not new, "keywords cut (requirements.md R1):\n" + "\n".join(new)
    fixed = sorted(set(KNOWN_KEYWORD_CUTS) - set(found))
    assert not fixed, f"no longer cut keywords, remove from KNOWN_KEYWORD_CUTS: {fixed}"
