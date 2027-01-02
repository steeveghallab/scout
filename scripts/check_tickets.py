"""The rules each ticket of docs/backlog/ follows, written once. scripts/pre_push_check.py checks the tickets a push
changes; tests/test_docs_consistency.py checks every ticket. A ticket is read alone: of the others, only the file
names are used (an ID is in one folder only)."""
import re
from collections.abc import Iterable, Mapping

BACKLOG = "docs/backlog"
INDEX = f"{BACKLOG}/index.md"
REQUIREMENTS = "docs/requirements.md"
PLAIN = ["Finished when", "Not included"]  # older tickets have neither
FIELDS = ["#", "Issue", "Plugin", "Requirement", "Today", "Proposed fix", "Expected behavior", *PLAIN, "Test live",
          "Unit test", "Depends on", "Release", "Status"]
FILLED = ["Plugin", "Today", "Proposed fix", "Expected behavior", *PLAIN, "Test live"]  # in a ticket not closed
TICKET = re.compile(rf"{BACKLOG}/([^/]+)/([A-Z]+\d+(?:\.[A-Z]*\d+)*)\.md")
CLOSED = re.compile(r"Done|Replaced by .+|Not needed\b.*")
OPEN = ("Open", "To be tested", "Needs answer", "To define")
LABEL = re.compile(r"|F\d+|S\d+\.[A-Z]?\d+")
PLUGIN_ID = re.compile(r"[PSFL]\d")
# Done in no published version: no tag names them.
NO_RELEASE = {"D122", "D123", "V50", "V50.2", "V50.3"}


def is_ticket(path: str) -> bool:
    """True for a .md file of docs/backlog/ other than index.md."""
    return path.startswith(f"{BACKLOG}/") and path.endswith(".md") and path != INDEX


def cells(line: str) -> list[str]:
    """The cells of a line of a table."""
    return [c.strip() for c in line.strip().strip("|").split("|")]


def folders(index: str) -> list[tuple[str, str]]:
    """Each folder index.md lists, and its `## ` section, in order."""
    found, section = [], ""
    for line in index.splitlines():
        section = line[3:] if line.startswith("## ") else section
        if section and (m := re.fullmatch(r"- `(.+)`", line)):
            found.append((m.group(1), section))
    return found


def _wrong_in(iid: str, text: str, section: str | None, known: set[str]) -> list[str]:
    """What is wrong in the text of ticket iid. section: its folder's in index.md; known: the sections of
    requirements.md."""
    lines = text.splitlines()
    if len(lines) != 5 or not re.match(r"# \S", lines[0]):
        return [f"{len(lines)} lines, not 5: its title (# …), an empty line, the table's header, its separator, its line"]
    names, values = cells(lines[2]), cells(lines[4])
    if names not in (FIELDS, [name for name in FIELDS if name not in PLAIN]):
        return [f"its fields are not those of {INDEX}: {', '.join(names)}"]
    if len(values) != len(names):
        return [f"its line holds {len(values)} cells, not {len(names)}"]
    cell, wrong = dict(zip(names, values)), []
    status, release = cell["Status"], cell["Release"]
    if cell["Issue"] != iid:
        wrong.append(f"its Issue cell is {cell['Issue'] or 'empty'}")
    if not LABEL.fullmatch(cell["#"]):
        wrong.append(f"its # is {cell['#']}, not empty or a label")
    closed = CLOSED.fullmatch(status)
    if not closed and status not in OPEN:
        wrong.append(f"its Status is {status or 'empty'}")
    elif not closed:
        wrong += [f"its {name} is empty" for name in FILLED if name in cell and not cell[name]]
        if section == "Done":
            wrong.append("it is open and its folder is under Done")
        if release:
            wrong.append(f"it is open, its Release is {release}")
    elif release and not re.fullmatch(r"\d+(\.\d+)+|Last", release):
        wrong.append(f"its Release is {release}")
    elif status == "Done" and not release and iid not in NO_RELEASE:
        wrong.append("it is Done with no Release")
    if closed:
        wrong += [f"its {name} is empty" for name in PLAIN if name in cell and not cell[name]]
    if PLUGIN_ID.match(iid):
        rule = cell["Requirement"]
        named = re.findall(r"\bR\d+\b|§\d+", rule)
        if not (named or "architecture.md" in rule) or any(name not in known for name in named):
            wrong.append(f"its Requirement names no existing section: {rule[:60] or 'empty'}")
        if not cell["#"] and re.search(r"[Pp]rofiles? \*\*\w+\*\*", cell["Test live"]):
            wrong.append("its Test live names a profile")
    return wrong


def wrong_tickets(changed: Iterable[str], files: Iterable[str], texts: Mapping[str, str]) -> list[str]:
    """'<ID>: <what is wrong>' for each fault of the changed tickets. files: the path of every ticket; texts: the
    text of the changed tickets, index.md and requirements.md. A deleted ticket (not in files) has one fault only:
    it was the last of a folder index.md still lists."""
    files, changed = set(files), set(changed)
    listed = dict(folders(texts.get(INDEX, "")))
    requirements = texts.get(REQUIREMENTS, "")
    known = {*re.findall(r"^### (R\d+) ", requirements, re.M),
             *(f"§{n}" for n in re.findall(r"^## (\d+)\. ", requirements, re.M))}
    places: dict[str, list[str]] = {}
    for path in files:
        places.setdefault(path.rpartition("/")[2], []).append(path)
    found = []
    for path in sorted(files.intersection(changed)):
        name = path.rpartition("/")[2]
        place = TICKET.fullmatch(path)
        if not place:
            found.append(f"{name.removesuffix('.md')}: {path} is not in a folder, {BACKLOG}/<folder>/<ID>.md")
            continue
        folder, iid = place.groups()
        wrong = [f"it is also in {other}" for other in sorted(places[name]) if other != path]
        if folder not in listed:
            wrong.append(f"its folder {folder} is not in {INDEX}")
        found += [f"{iid}: {fault}" for fault in wrong + _wrong_in(iid, texts[path], listed.get(folder), known)]
    kept = {path.split("/")[2] for path in files}
    for path in sorted(changed - files):
        place = TICKET.fullmatch(path)
        if place and place[1] in listed and place[1] not in kept:
            found.append(f"{place[2]}: its folder {place[1]} holds no ticket and is still in {INDEX}")
    return found
