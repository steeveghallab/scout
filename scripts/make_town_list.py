"""Build site/lib/towns.tsv.gz, the town list the jobs page checks a new place against (site/lib/towns.ts),
from the place data of src/discovery/places.py (`cache/places/`, or SCOUT_PLACES_DB). Run by hand after the
place data is rebuilt; the file is committed.

One line per row, tab-separated, sorted, each line once:
    T  name  country  region  people  latitude  longitude   a name of a place with people or a seat and at least
                                                            limits.town_list_min_people people (settings.yaml)
    C  name  country                                         a name of a country
    R  name  country  region                                 a name of a region
    CN country  name                                         the country's English name (countryInfo.txt)
    RN country  region  name                                 the region's name (admin1CodesASCII.txt)
Names are folded as places.py folds them.

Usage:
    python scripts/make_town_list.py
"""
import gzip
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from config import load_config  # noqa: E402
from discovery.places import PLACES_DB  # noqa: E402

OUT = Path(__file__).parent.parent / "site" / "lib" / "towns.tsv.gz"


def write_town_list(db: Path, out: Path, min_people: int) -> None:
    con = sqlite3.connect(f"file:{db.as_posix()}?mode=ro", uri=True)
    rows = {"\t".join(["T", name, cc, admin1 or "", str(pop), f"{lat:.3f}", f"{lon:.3f}"])
            for name, cc, admin1, pop, lat, lon in con.execute(
                "SELECT name, cc, admin1, pop, lat, lon FROM place WHERE big = 1 AND pop >= ?", (min_people,))}
    rows |= {f"C\t{name}\t{cc}" for name, cc in con.execute("SELECT name, cc FROM country")}
    rows |= {f"R\t{name}\t{cc}\t{admin1}" for name, cc, admin1 in con.execute("SELECT name, cc, admin1 FROM region")}
    con.close()
    for line in (db.parent / "countryInfo.txt").read_text(encoding="utf-8").splitlines():
        if line.strip() and not line.startswith("#"):
            cols = line.split("\t")
            rows.add(f"CN\t{cols[0]}\t{cols[4]}")
    for line in (db.parent / "admin1CodesASCII.txt").read_text(encoding="utf-8").splitlines():
        if line.strip():
            key, _, ascii_name, *_ = line.split("\t")
            cc, _, code = key.partition(".")
            rows.add(f"RN\t{cc}\t{code}\t{ascii_name}")
    out.write_bytes(gzip.compress("\n".join(sorted(rows)).encode("utf-8"), compresslevel=9, mtime=0))


if __name__ == "__main__":
    write_town_list(PLACES_DB, OUT, load_config()["limits"]["town_list_min_people"])
    print(f"{OUT}: {OUT.stat().st_size // 1000} KB")
